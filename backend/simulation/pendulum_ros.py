"""Optional, one-way Gazebo → ROS 2 transport for the isolated pendulum lesson."""

import asyncio
from contextlib import asynccontextmanager, ExitStack
import math
import os
from pathlib import Path
import sys


def configure_local_ros(session_id):
    """The provider is a dedicated child. Never inherit remote discovery or a shared topic."""
    if os.environ.get("ROS_DISTRO") != "jazzy":
        raise RuntimeError("Для канала ROS 2 активируйте окружение Jazzy перед запуском Desktop.")
    for key in (
        "ROS_STATIC_PEERS", "ROS_DISCOVERY_SERVER", "ROS_LOCALHOST_ONLY",
        "FASTRTPS_DEFAULT_PROFILES_FILE", "FASTDDS_DEFAULT_PROFILES_FILE",
    ):
        os.environ.pop(key, None)
    os.environ.update(
        ROS_AUTOMATIC_DISCOVERY_RANGE="LOCALHOST",
        RMW_IMPLEMENTATION="rmw_fastrtps_cpp",
        SKIP_DEFAULT_XML="1",
        ROS_DOMAIN_ID=str(1 + int(session_id[:8], 16) % 100),
    )
    return f"/operator/lesson_{session_id}/odometry"


def bridge_arguments(gz_topic, ros_topic):
    # '[' is the GZ→ROS direction. Do not expose a reverse channel to the simulator.
    return (
        f"{gz_topic}@nav_msgs/msg/Odometry[gz.msgs.Odometry",
        "--ros-args", "-r", f"{gz_topic}:={ros_topic}",
    )


def receive_odometry(publish):
    last_stamp = None

    def receive(message):
        nonlocal last_stamp
        point = message.pose.pose.position
        stamp = message.header.stamp
        key = (stamp.sec, stamp.nanosec)
        if not (math.isfinite(point.x) and math.isfinite(point.y)):
            return
        if not 0 <= stamp.nanosec < 1_000_000_000 or stamp.sec < 0:
            return
        # A duplicate or delayed frame cannot refresh the Dashboard UTC receipt time.
        if last_stamp is None or key > last_stamp:
            publish(point)
            last_stamp = key

    return receive


async def watch_bridge(bridge, executor):
    while bridge.returncode is None:
        # Keep the HTTP loop responsive. The subscription holds only the latest observation.
        executor.spin_once(timeout_sec=0.0)
        await asyncio.sleep(0.01)
    raise RuntimeError(f"Мост ros_gz_bridge завершился. Код {bridge.returncode}.")


@asynccontextmanager
async def ros_odometry(session_id, gz_topic, publish, stop_process):
    topic = configure_local_ros(session_id)
    try:
        from ament_index_python.packages import get_package_prefix, PackageNotFoundError
        from nav_msgs.msg import Odometry
        import rclpy
        from rclpy.executors import SingleThreadedExecutor
        from rclpy.signals import SignalHandlerOptions
    except ImportError as error:
        print(error, file=sys.stderr)
        raise RuntimeError("Проверьте доступность rclpy, nav_msgs и зависимостей Jazzy в Python занятия.") from error
    try:
        prefix = get_package_prefix("ros_gz_bridge")
    except PackageNotFoundError as error:
        raise RuntimeError("Установите ros-jazzy-ros-gz-bridge и активируйте окружение Jazzy.") from error
    executable = Path(prefix) / "lib" / "ros_gz_bridge" / "parameter_bridge"

    with ExitStack() as cleanup:
        rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
        cleanup.callback(rclpy.try_shutdown)
        node = rclpy.create_node(
            f"pendulum_{session_id}", enable_rosout=False, start_parameter_services=False,
        )
        cleanup.callback(node.destroy_node)
        node.create_subscription(Odometry, topic, receive_odometry(publish), 1)
        executor = SingleThreadedExecutor()
        cleanup.callback(executor.shutdown)
        executor.add_node(node)
        bridge = await asyncio.create_subprocess_exec(
            str(executable), *bridge_arguments(gz_topic, topic),
            stdin=asyncio.subprocess.DEVNULL, stdout=sys.stderr,
        )
        watching = asyncio.create_task(watch_bridge(bridge, executor))
        try:
            yield watching
        finally:
            watching.cancel()
            await asyncio.gather(watching, return_exceptions=True)
            await stop_process(bridge)
