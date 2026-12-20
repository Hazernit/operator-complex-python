"""Capture only a fresh Waffle window in the private Xvfb of gazebo_tb3_acceptance.sh."""

import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
from time import monotonic, sleep

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import Gdk, GdkX11


def wait_for(process, probe):
    deadline = monotonic() + 40
    while process.poll() is None and monotonic() < deadline:
        if result := probe():
            return result
        sleep(0.3)
    raise RuntimeError(f"Нет подтверждения {probe.__name__}, код Gazebo {process.poll()}")


def window_id():
    tree = subprocess.check_output(["xwininfo", "-root", "-tree"], text=True, timeout=4)
    for line in tree.splitlines():
        match = re.search(r'^\s*(0x[0-9a-f]+) "([^"]+)":\s+\("gz-sim-gui"[^)]*\)\s+(\d+)x(\d+)\+', line)
        if match and "gazebo" in match[2].lower() and int(match[3]) >= 600 and int(match[4]) >= 400:
            return int(match[1], 16)


def capture(xid, path):
    window = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), xid)
    pixels = Gdk.pixbuf_get_from_window(window, 0, 0, window.get_width(), window.get_height())
    pixels.savev(str(path), "png", ["compression"], ["9"])
    print(path.name, pixels.get_width(), pixels.get_height())


def command(*args):
    return subprocess.check_output(["gz", *args], text=True, timeout=10)


def camera_ready():
    return "/gui/move_to/pose" in command("service", "-l").splitlines()


def run(output):
    if [name for _, name in socket.if_nameindex()] != ["lo"] or "xvfb-run." not in os.getenv("XAUTHORITY", ""):
        raise RuntimeError("Требуются отдельные Xvfb и сетевое пространство с lo.")
    app = subprocess.Popen(["/usr/bin/python3", "simulation/gazebo/tb3_lesson.py"],
                           stdout=subprocess.PIPE, text=True, start_new_session=True)
    try:
        # Only the first line comes through this pipe. Drain the small launcher log after exit.
        partition = app.stdout.readline().strip()
        print(partition)
        if not re.fullmatch(r"GZ_PARTITION operator-tb3-[0-9a-f]{32}", partition):
            raise RuntimeError("Раздел нового занятия не определён.")
        os.environ["GZ_PARTITION"] = partition.split()[1]
        xid = wait_for(app, window_id)
        wait_for(app, camera_ready)
        # Keep the pointer over the empty desktop, away from Gazebo's tooltips.
        display = Gdk.Display.get_default()
        display.get_default_seat().get_pointer().warp(display.get_default_screen(), 1550, 960)
        display.flush()
        models = command("model", "--list")
        print(models)
        if not all(name in models for name in ("turtlebot3_world", "turtlebot3_waffle")):
            raise RuntimeError("Модель или мир отсутствуют.")
        sleep(2)
        capture(xid, output / "world.png")
        # This service moves the viewing camera only.
        result = command("service", "-s", "/gui/move_to/pose", "--reqtype", "gz.msgs.GUICamera",
                         "--reptype", "gz.msgs.Boolean", "--timeout", "3000", "--req",
                         "pose: {position: {x: -1.61, y: -0.72, z: 0.44}, "
                         "orientation: {x: -0.28466, y: 0.07332, z: 0.92561, w: 0.23840}}")
        if "data: true" not in result:
            raise RuntimeError("Камера не подтвердила смену ракурса.")
        sleep(2)
        capture(xid, output / "waffle.png")
        if (output / "world.png").read_bytes() == (output / "waffle.png").read_bytes():
            raise RuntimeError("Снимки до и после смены ракурса совпали.")
    finally:
        if app.poll() is None:
            app.send_signal(signal.SIGINT)
        try:
            print(app.communicate(timeout=14)[0])
        except subprocess.TimeoutExpired:
            app.kill()
            app.wait()
            raise
    if app.returncode:
        raise RuntimeError(f"Код завершения урока {app.returncode}")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
