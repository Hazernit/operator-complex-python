"""Measure the native GUI camera using Gazebo CameraFps, on a private Xvfb only."""

import json
import os
import re
import signal
import subprocess as sp
import sys
import time
import uuid
from pathlib import Path

import gi

if not __debug__:
    raise SystemExit("Assertions required. Unset PYTHONOPTIMIZE and remove -O.")

gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import Gdk, GdkX11

sys.path.insert(0, sys.argv[1])
from fleet_scene import build_world, read_catalog, gui_config

os.environ["GZ_PARTITION"] = "oc-gui-" + uuid.uuid4().hex
out = Path(sys.argv[2])
out.mkdir()
(out / "harbor.sdf").write_bytes(build_world(read_catalog()))
(out / "fps.config").write_bytes(
    gui_config()
    + b"""
<plugin filename="CameraFps" name="Camera FPS">
<gz-gui><title>Camera FPS</title>
<property type="bool" key="showTitleBar">false</property>
<property type="string" key="state">floating</property>
<property type="double" key="width">180</property>
<property type="double" key="height">65</property>
<anchors target="3D View"><line own="left" target="left"/><line own="top" target="top"/></anchors>
</gz-gui></plugin>"""
)
with (out / "server.log").open("w") as log:
    t = time.monotonic()
    p = sp.Popen(
        [
            "gz",
            "sim",
            "-r",
            "--seed",
            "2026",
            str((out / "harbor.sdf").resolve()),
            "--gui-config",
            str((out / "fps.config").resolve()),
        ],
        start_new_session=True,
        stdout=log,
        stderr=sp.STDOUT,
    )
    try:
        while time.monotonic() - t < 25:
            tree = sp.check_output(["xwininfo", "-root", "-tree"], text=True)
            m = re.search(
                r'^\s*(0x[0-9a-f]+) "Gazebo Sim":\s+\("gz-sim-gui"', tree, re.M
            )
            if m:
                break
            time.sleep(0.2)
        assert m
        win = GdkX11.X11Window.foreign_new_for_display(
            Gdk.Display.get_default(), int(m[1], 16)
        )
        times = []
        for i in range(10):
            time.sleep(4 if not i else 1)
            times.append(time.monotonic() - t)
            pix = Gdk.pixbuf_get_from_window(
                win,
                0,
                0,
                win.get_width() if i in (0, 9) else 220,
                win.get_height() if i in (0, 9) else 155,
            )
            pix.savev(str(out / f"fps-{i}.png"), "png", [], [])
        (out / "time_s.json").write_text(json.dumps(times))
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGINT)
        try:
            p.wait(7)
        except sp.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
# Read only the renderer log from the isolated Gazebo profile.
f = Path.home() / ".gz" / "rendering" / "ogre2.log"
if f.is_file():
    (out / "renderer.txt").write_text(
        "\n".join(
            x
            for x in f.read_text(errors="replace").splitlines()
            if "GL_RENDERER" in x or "GL_VERSION" in x or "GL_VENDOR" in x
        )
    )
print(p.returncode)
