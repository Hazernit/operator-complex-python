"""Desktop subprocess for the isolated Gazebo Harmonic harbor lesson on Ubuntu."""

import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from uuid import uuid4

from fleet_scene import CATALOG, build_world, gui_config, read_catalog, scene_identity
from fleet_stream import Measurements, configure, dependencies, ros_reader, set_pause, subscribe


def _json(event):
    return json.dumps(event, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def announce(**fields):
    print(_json(fields), flush=True)


def activate():
    """Never use the Qt / Python libraries bundled with the parent Desktop."""
    if sys.platform != "linux" or not Path("/opt/ros/jazzy/setup.bash").is_file():
        raise RuntimeError("Для занятия нужны Ubuntu 24.04, ROS 2 Jazzy и Gazebo Harmonic")
    if os.environ.get("_OPERATOR_FLEET_BOOT") == str(os.getpid()):
        os.environ.pop("_OPERATOR_FLEET_BOOT")
        return
    env = {k: v for k, v in os.environ.items() if not k.startswith((
        "LD_LIBRARY_PATH", "PYTHON", "VIRTUAL_ENV", "QT_", "QML", "GZ_", "IGN_", "ROS_",
        "AMENT_", "COLCON_", "RMW_", "CMAKE_PREFIX_PATH", "BASH_ENV", "BASH_FUNC_", "_PYI_"))}
    env.update(PATH="/usr/bin:/bin", _OPERATOR_FLEET_BOOT=str(os.getpid()), PYTHONUTF8="1")
    # Pass all paths and names as distinct argv items, never as shell code.
    os.execve("/bin/bash", ["bash", "--noprofile", "--norc", "-c",
        'source /opt/ros/jazzy/setup.bash >&2 && exec /usr/bin/python3 -sBu "$@"',
        "operator-harbor", *sys.argv], env)


class Journal:
    def __init__(self, path, session, output):
        self.path = str(path)
        self.session = session
        self.output = output
        self.frames = 0
        self.partial_frames = 0

    def send(self, event, **fields):
        record = {"type": event, "session_id": self.session, **fields}
        if event == "frame":
            self.frames += 1
            record["sequence"] = self.frames
            if any(row["status"] != "valid" for row in fields["vehicles"]):
                self.partial_frames += 1
        record["received_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        line = _json(record)
        self.output.write(line + "\n")
        self.output.flush()
        print(line, flush=True)


class Children:
    def __init__(self, managed):
        self.managed = managed
        self.processes = {}

    def start(self, role, argv):
        # SIGKILL cannot run the controller's finally blocks. Let Linux stop each
        # service if its parent dies, including a race before setpriv ran. Avoid
        # preexec_fn here because ROS and Gazebo already own background threads.
        guarded = ["/usr/bin/setpriv", "--pdeathsig", "KILL", "--", "/bin/sh", "-c",
                   'test "$PPID" = "$1" || exit 125\nshift\nexec "$@"',
                   "operator-harbor-child", str(os.getpid()), *argv]
        self.processes[role] = subprocess.Popen(
            guarded, stdin=subprocess.DEVNULL, stdout=sys.stderr, start_new_session=not self.managed,
        )

    def stop(self):
        # Only signal owned children. A Qt-managed session includes the controller itself.
        for sig, timeout in ((signal.SIGINT, 3.0), (signal.SIGTERM, 1.0), (signal.SIGKILL, 0.7)):
            alive = [proc for proc in self.processes.values() if proc.poll() is None]
            if not alive:
                return
            for proc in alive:
                try:
                    if self.managed:
                        proc.send_signal(sig)
                    else:
                        os.killpg(proc.pid, sig)
                except ProcessLookupError:
                    pass
            deadline = time.monotonic() + timeout
            for proc in alive:
                try:
                    proc.wait(timeout=max(0.0, deadline - time.monotonic()))
                except subprocess.TimeoutExpired:
                    pass
        if any(proc.poll() is None for proc in self.processes.values()):
            raise RuntimeError("Не все дочерние процессы завершились")

    def closed(self, ready):
        for role, proc in self.processes.items():
            code = proc.poll()
            if code is not None:
                if role == "GUI" and ready and code == 0:
                    return True
                raise RuntimeError(f"{role} завершился. Код {code}. Проверьте диагностику Gazebo")
        return False


class Commands:
    def __init__(self):
        self.buffer = b""
        self.interrupted = False

    def interrupt(self, *_):
        self.interrupted = True

    def read(self):
        if self.interrupted:
            return "signal"
        if b"\n" not in self.buffer:
            if not select.select([sys.stdin], [], [], 0.01)[0]:
                return None
            chunk = os.read(sys.stdin.fileno(), 1024)
            if not chunk:
                return "eof"
            self.buffer += chunk
            if len(self.buffer) > 2048:
                raise ValueError("Слишком длинная команда")
        if b"\n" in self.buffer:
            line, self.buffer = self.buffer.split(b"\n", 1)
            cmd = line.decode("ascii").strip()
            if cmd not in ("stop", "pause", "resume"):
                raise ValueError("Доступны pause, resume и stop")
            return cmd
        return None


def watch(journal, commands, processes, node, data, executor, gui):
    ready = False
    paused = False
    camera = not gui
    now = time.monotonic()
    next_frame = next_camera = now
    deadline = now + 35
    while True:
        command = commands.read()
        if command in ("stop", "signal", "eof"):
            return command
        if processes.closed(ready):
            return "window_closed"
        if command in ("pause", "resume") and ready:
            set_pause(node, command == "pause")
        if executor is not None:
            for _ in data.models:
                executor.spin_once(timeout_sec=0.0)
        now = time.monotonic()
        if not camera and now >= next_camera:
            camera = "/gui/move_to/pose" in node.service_list()
            next_camera = now + 0.25
        if data.reset:
            raise RuntimeError("Время Gazebo сброшено. Начните новое занятие, чтобы не смешивать записи")
        if ready and data.paused != paused:
            paused = data.paused
            journal.send("paused" if paused else "resumed")
            deadline = now + 5.0
        if ready and now - data.heartbeat > 5.0:
            raise RuntimeError("Потеряна связь с миром Gazebo")
        if paused:
            continue
        if now > deadline:
            if not camera:
                raise RuntimeError("Не удалось открыть 3D-вид. Проверьте дисплей и драйвер OpenGL")
            raise RuntimeError("Нет синхронных показаний Gazebo. Проверьте одометрию и датчики")
        if camera and data.heartbeat and now >= next_frame:
            frame = data.take()
            if frame is None:
                continue
            if not ready:
                ready = True
                journal.send("ready", result_path=journal.path)
            journal.send("frame", **frame)
            next_frame = now + 0.19
            if any(row["status"] == "valid" for row in frame["vehicles"]):
                deadline = now + 5.0


def run(args, models, world, gz, journal):
    commands = Commands()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, commands.interrupt)
    journal.send("starting", schema_version=1, observation_policy="partial-v1", source="simulation", models=models,
                 transport=args.transport, result_path=journal.path, **scene_identity(models, world.read_bytes()))
    reason = "error"
    try:
        with ExitStack() as cleanup:
            data = Measurements(models)
            ros = args.transport == "ros2"
            node = subscribe(cleanup, data, ros)
            executor = None
            if ros:
                executor, bridge = ros_reader(cleanup, data, journal.session)
            children = Children(args.managed_group)
            cleanup.callback(children.stop)
            if ros:
                children.start("ros_gz_bridge", bridge)
            cmd = [gz, "sim", "--force-version", "8", "-v", "1"]
            children.start("Gazebo", cmd + ["-s", "-r", str(world)])
            if not args.headless:
                config = world.with_suffix(".config")
                config.write_bytes(gui_config())
                children.start("GUI", cmd + ["-g", "--gui-config", str(config)])
            reason = watch(journal, commands, children, node, data, executor, not args.headless)
    except BrokenPipeError:
        # The parent vanished. ExitStack has already stopped every owned child.
        return 1
    except Exception as error:
        reason = "error"
        journal.send("error", message=str(error))
    journal.send("stopped", frames=journal.frames, partial_frames=journal.partial_frames,
                 reason=reason, result_path=journal.path)
    os.fsync(journal.output.fileno())
    return int(reason == "error")


def main():
    parser = argparse.ArgumentParser(description="Гражданский учебный полигон Gazebo Harmonic")
    parser.add_argument("--check", action="store_true", help="проверить манифест, окружение и SDF")
    parser.add_argument("--manifest", type=Path, default=CATALOG)
    parser.add_argument("--models", help="uav,ugv,usv или их подмножество")
    parser.add_argument("--output-dir", type=Path, default=Path.home() / "OperatorComplex" / "lessons")
    parser.add_argument("--transport", choices=("gazebo", "ros2"), default="gazebo")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--managed-group", action="store_true", help="отдельная сессия под управлением Desktop")
    args = parser.parse_args()
    try:
        activate()
        if args.managed_group and os.getsid(0) != os.getpid():
            raise RuntimeError("Для --managed-group требуется отдельная сессия процесса")
        models = read_catalog(args.manifest, args.models)
        session = uuid4().hex
        configure(session)
        gz = shutil.which("gz")
        if not gz:
            raise RuntimeError("Установите Gazebo Harmonic для ROS 2 Jazzy")
        if not os.access("/usr/bin/setpriv", os.X_OK):
            raise RuntimeError("Установите util-linux для безопасной остановки процессов занятия")
        dependencies(args.transport == "ros2")
        with tempfile.TemporaryDirectory(prefix="operator-harbor-") as work:
            world = Path(work) / "harbor.sdf"
            world.write_bytes(build_world(models))
            if args.check:
                versions = subprocess.run([gz, "sim", "--force-version", "8", "--versions"],
                                          stdout=subprocess.PIPE, text=True, timeout=8)
                if versions.returncode or not any(v.startswith("8.") for v in versions.stdout.split()):
                    raise RuntimeError("Нужен Gazebo Harmonic 8 для ROS 2 Jazzy")
                result = subprocess.run([gz, "sdf", "-k", str(world)], stdout=sys.stderr, timeout=10)
                if result.returncode:
                    raise RuntimeError("Gazebo отклонил созданный мир SDF")
                announce(type="checked", models=[{k: m[k] for k in ("id", "name", "color")} for m in models])
                return 0
            if not args.headless and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
                raise RuntimeError("Не найден графический сеанс. Войдите в рабочий стол Ubuntu")
            folder = args.output_dir.resolve()
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            path = folder / f"harbor-{session}.jsonl"
            with open(path, "x", encoding="utf-8", opener=lambda p, f: os.open(p, f, 0o600)) as output:
                return run(args, models, world, gz, Journal(path, session, output))
    except BrokenPipeError:
        return 1
    except (ImportError, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        announce(type="error", message=str(error))
        return 1


if __name__ == "__main__":
    sys.exit(main())
