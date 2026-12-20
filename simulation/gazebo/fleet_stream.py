"""Synchronize real Gazebo measurements at one simulation timestamp."""

import math
import os
from pathlib import Path
import threading
import time

from fleet_scene import SENSORS, WORLD


def _stamp(seconds, nanos):
    return seconds * 1_000_000_000 + nanos if seconds >= 0 and 0 <= nanos < 1_000_000_000 else -1


class Measurements:
    """Only complete, strictly newer sets are eligible for publication."""

    def __init__(self, models):
        self.models = models
        self.lock = threading.Lock()
        self.pending = {}
        self.last = -1
        self.paused = False
        self.heartbeat = 0
        self.clock = -1
        self.reset = False
        self.count = len(models) * 2

    def update_stats(self, stats):
        with self.lock:
            tick = _stamp(stats.sim_time.sec, stats.sim_time.nsec)
            if tick < self.clock:
                self.reset = True
            self.clock = tick
            self.paused = stats.paused
            self.heartbeat = time.monotonic()

    def add(self, stamp, key, values):
        if not all(math.isfinite(x) for x in values):
            return
        with self.lock:
            if stamp <= self.last:
                return
            self.pending.setdefault(stamp, {}).setdefault(key, values)
            # Bound memory when a transport is late or disconnected.
            if len(self.pending) > 40:
                del self.pending[min(self.pending)]

    def odom(self, key, msg, ros=False):
        t = msg.header.stamp
        stamp = _stamp(t.sec, t.nanosec if ros else t.nsec)
        p = msg.pose.pose.position if ros else msg.pose.position
        v = msg.twist.twist.linear if ros else msg.twist.linear
        self.add(stamp, (key, "odom"), (p.x, p.y, p.z, math.hypot(v.x, v.y, v.z)))

    def sensor(self, key, msg):
        t = msg.header.stamp
        if key == "uav":
            value = msg.vertical_position + msg.vertical_reference
        elif key == "ugv":
            value = math.degrees(msg.angular_velocity.z)
        else:
            value = msg.field_tesla.x * 1e6
        self.add(_stamp(t.sec, t.nsec), (key, "sensor"), (value,))

    def take(self):
        with self.lock:
            stamp = max((s for s, frame in self.pending.items() if len(frame) == self.count), default=-1)
            if stamp < 0:
                return None
            self.last = stamp
            frame = self.pending[stamp]
            self.pending = {s: f for s, f in self.pending.items() if s > stamp}
        vehicles = []
        for model in self.models:
            key = model["id"]
            x, y, z, speed = frame[key, "odom"]
            vehicles.append({
                "id": key, "name": model["name"], "x_m": x, "y_m": y, "z_m": z,
                "speed_mps": speed, "sensor": SENSORS[key], "value": frame[key, "sensor"][0],
                "unit": {"uav": "м", "ugv": "°/с", "usv": "мкТл"}[key],
            })
        return {"sim_time_s": stamp / 1e9, "vehicles": vehicles}


def configure(session):
    for key in ("GZ_RELAY", "GZ_SIM_SERVER_CONFIG_PATH", "ROS_STATIC_PEERS", "ROS_DISCOVERY_SERVER",
                "ROS_LOCALHOST_ONLY", "FASTRTPS_DEFAULT_PROFILES_FILE", "FASTDDS_DEFAULT_PROFILES_FILE"):
        os.environ.pop(key, None)
    os.environ.update(GZ_IP="127.0.0.1", GZ_PARTITION=f"operator-harbor-{session}",
                      ROS_AUTOMATIC_DISCOVERY_RANGE="LOCALHOST", RMW_IMPLEMENTATION="rmw_fastrtps_cpp",
                      SKIP_DEFAULT_XML="1", ROS_DOMAIN_ID=str(1 + int(session[:8], 16) % 100))


def dependencies(ros):
    from gz.transport13 import Node
    from gz.msgs10.altimeter_pb2 import Altimeter
    from gz.msgs10.imu_pb2 import IMU
    from gz.msgs10.magnetometer_pb2 import Magnetometer
    from gz.msgs10.odometry_pb2 import Odometry
    from gz.msgs10.world_stats_pb2 import WorldStatistics

    if ros:
        import rclpy
        from nav_msgs.msg import Odometry as RosOdometry
        if not os.access(BRIDGE, os.X_OK):
            raise RuntimeError("Установите ros-jazzy-ros-gz-bridge")
    return Node, WorldStatistics, Odometry, {"uav": Altimeter, "ugv": IMU, "usv": Magnetometer}


BRIDGE = Path("/opt/ros/jazzy/lib/ros_gz_bridge/parameter_bridge")


def subscribe(cleanup, data, ros):
    Node, Stats, Odom, types = dependencies(ros)
    node = Node()

    def listen(kind, topic, callback):
        if not node.subscribe(kind, topic, callback):
            raise RuntimeError(f"Не удалось подписаться на {topic}")
        cleanup.callback(node.unsubscribe, topic)

    listen(Stats, f"/world/{WORLD}/stats", data.update_stats)
    for model in data.models:
        key = model["id"]
        listen(types[key], f"/operator/{key}/{SENSORS[key]}", lambda msg, k=key: data.sensor(k, msg))
        if not ros:
            listen(Odom, f"/model/{key}/odometry", lambda msg, k=key: data.odom(k, msg))
    return node


def ros_reader(cleanup, data, session):
    import rclpy
    from nav_msgs.msg import Odometry
    from rclpy.executors import SingleThreadedExecutor
    from rclpy.signals import SignalHandlerOptions

    rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
    cleanup.callback(rclpy.try_shutdown)
    node = rclpy.create_node(f"harbor_{session}", enable_rosout=False, start_parameter_services=False)
    cleanup.callback(node.destroy_node)
    executor = SingleThreadedExecutor()
    cleanup.callback(executor.shutdown)
    executor.add_node(node)
    argv = [str(BRIDGE)]
    remaps = ["--ros-args"]
    for model in data.models:
        key = model["id"]
        source = f"/model/{key}/odometry"
        topic = f"/operator/lesson_{session}/{key}/odometry"
        argv.append(f"{source}@nav_msgs/msg/Odometry[gz.msgs.Odometry")
        remaps.extend(["-r", f"{source}:={topic}"])
        node.create_subscription(Odometry, topic, lambda msg, k=key: data.odom(k, msg, ros=True), 5)
    return executor, argv + remaps


def set_pause(node, pause):
    from gz.msgs10.boolean_pb2 import Boolean
    from gz.msgs10.world_control_pb2 import WorldControl

    ok, reply = node.request(f"/world/{WORLD}/control", WorldControl(pause=pause), WorldControl, Boolean, 700)
    if not ok or not reply.data:
        raise RuntimeError("Gazebo не подтвердил изменение состояния мира")
