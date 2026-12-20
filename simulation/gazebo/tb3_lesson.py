"""Reproduce the local TurtleBot3 Waffle lesson from nav2_minimal_tb3_sim 1.0.1."""

import argparse
from contextlib import contextmanager
from hashlib import sha256
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
from threading import Event
from time import monotonic
from uuid import uuid4
from xml.etree import ElementTree as ET


MANIFEST = Path(__file__).with_name("tb3-1.0.1.sha256")


def verify_inputs(share):
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        expected, name = line.split("  ", 1)
        if sha256((share / name).read_bytes()).hexdigest() != expected:
            raise RuntimeError(f"Контрольная сумма {name} не совпадает с набором 1.0.1.")
        print(f"OK {name}", flush=True)


def expand(path):
    return ET.fromstring(subprocess.check_output(["xacro", path, "headless:=false"], timeout=10))


def prepare(share, path):
    verify_inputs(share)
    document = expand(share / "worlds/tb3_sandbox.sdf.xacro")
    world = document.find("world")
    # Keep upstream files untouched. Disambiguate only names shared by visuals and collisions.
    symbol = ET.parse(share / "models/turtlebot3_world/model.sdf").find("model")
    for link in symbol.findall("link"):
        collisions = {element.get("name") for element in link.findall("collision")}
        for visual in link.findall("visual"):
            if visual.get("name") in collisions:
                visual.set("name", visual.get("name") + "_visual")
    wrapper = world.find("model[@name='turtlebot3_world']")
    wrapper.remove(wrapper.find("include"))
    wrapper.append(symbol)
    robot = expand(share / "urdf/gz_waffle.sdf.xacro").find("model")
    robot.find("pose").text = "-2 -0.5 0.01 0 0 0"
    world.append(robot)
    ET.ElementTree(document).write(path, encoding="utf-8", xml_declaration=True)
    print("SDF SHA-256", sha256(path.read_bytes()).hexdigest(), flush=True)
    subprocess.run(["gz", "sdf", "-k", path], check=True, timeout=15)


def stop_simulation(process):
    if process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGINT)
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        raise RuntimeError("Gazebo не завершился за 8 секунд.") from None
    except ProcessLookupError:
        process.wait()


@contextmanager
def launch(command):
    """Each service has its own process group and closes before returning a recording."""
    guarded = ["/usr/bin/setpriv", "--pdeathsig", "KILL", "--", "/bin/sh", "-c",
               'test "$PPID" = "$1" || exit 125\nshift\nexec "$@"',
               "tb3-lesson", str(os.getpid()), *command]
    with subprocess.Popen(guarded, start_new_session=True, stdin=subprocess.DEVNULL) as process:
        try:
            yield process
        finally:
            stop_simulation(process)
        if process.returncode:
            raise RuntimeError(f"{command[0]} завершился с кодом {process.returncode}.")


def probe(path):
    from gz.msgs10.imu_pb2 import IMU
    from gz.msgs10.laserscan_pb2 import LaserScan
    from gz.msgs10.odometry_pb2 import Odometry
    from gz.transport13 import Node

    checks = {
        "/odom": (Odometry, lambda m: m.pose.HasField("position") and math.isfinite(m.pose.position.x)),
        "/imu": (IMU, lambda m: m.HasField("linear_acceleration") and math.isfinite(m.linear_acceleration.z)),
        "/scan": (LaserScan, lambda m: len(m.ranges) == m.count > 0 and any(map(math.isfinite, m.ranges))),
    }
    node = Node()
    received = {topic: Event() for topic in checks}

    def callback(topic, valid):
        def observe(message):
            if valid(message):
                received[topic].set()

        return observe

    for topic, (schema, valid) in checks.items():
        if not node.subscribe(schema, topic, callback(topic, valid)):
            raise RuntimeError(f"Ошибка подписки на {topic}.")
    command = ["gz", "sim", "--force-version", "8", "-r", "-s", "--headless-rendering", path]
    with launch(command) as process:
        try:
            deadline = monotonic() + 40
            while pending := [topic for topic, event in received.items() if not event.is_set()]:
                if process.poll() is not None or monotonic() >= deadline:
                    raise RuntimeError(f"Нет данных Gazebo по {', '.join(pending)}. Проверьте EGL и ресурсы.")
                received[pending[0]].wait(0.2)
            print("Получены данные Gazebo: /odom, /imu, /scan.", flush=True)
        finally:
            for topic in received:
                node.unsubscribe(topic)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="сверить файлы и SDF без запуска")
    mode.add_argument("--probe", action="store_true", help="проверить датчики без окна, нужен EGL")
    mode.add_argument("--record", type=Path, metavar="FILE", help="сохранить выборку ROS 2 в новый JSON")
    args = parser.parse_args()
    if args.record is not None and os.path.lexists(args.record):
        raise RuntimeError("Выберите новое имя записи, существующий файл не заменяется.")
    if os.environ.get("ROS_DISTRO") != "jazzy":
        raise RuntimeError("Выполните source /opt/ros/jazzy/setup.bash.")
    from ament_index_python.packages import get_package_share_directory

    share = Path(get_package_share_directory("nav2_minimal_tb3_sim"))
    os.environ.update(
        GZ_PARTITION=f"operator-tb3-{uuid4().hex}", GZ_IP="127.0.0.1",
        GZ_SIM_RESOURCE_PATH=f"{share / 'models'}:{share.parent}", SDF_PATH=str(share / "models"),
    )
    os.environ.pop("GZ_RELAY", None)
    print("GZ_PARTITION", os.environ["GZ_PARTITION"], flush=True)
    with tempfile.TemporaryDirectory(prefix="operator-tb3-") as work:
        path = Path(work) / "lesson.sdf"
        prepare(share, path)
        if args.probe:
            probe(path)
        elif args.record is not None:
            import tb3_recording

            data = tb3_recording.record(path, launch)
            tb3_recording.save(data, args.record)
            tb3_recording.report(data)
        elif not args.check:
            command = ["gz", "sim", "--force-version", "8", "-r", path]
            with launch(command) as process:
                try:
                    process.wait()
                except KeyboardInterrupt:
                    pass  # launch() shuts down only this lesson's process group.


def terminate(signum, frame):
    raise KeyboardInterrupt


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, terminate)
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (ImportError, KeyError, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Урок TurtleBot3 недоступен. {error}")
