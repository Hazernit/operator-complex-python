"""Sensor throughput and simulation clock. Pass path to the #168 simulation/gazebo directory and backend."""

import json
import os
import signal
import subprocess as sp
import sys
import time
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image as Picture

if not __debug__:
    raise SystemExit("Assertions required. Unset PYTHONOPTIMIZE and remove -O.")

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from fleet_scene import build_world, read_catalog

mode = sys.argv[2]
out = Path("camera-" + mode + (("-" + sys.argv[3]) if len(sys.argv) > 3 else ""))
out.mkdir()
os.environ.update(GZ_PARTITION="oc-cam-" + uuid.uuid4().hex)
from gz.transport13 import Node
from gz.msgs10.image_pb2 import Image
from gz.msgs10.world_stats_pb2 import WorldStatistics

root = ET.fromstring(build_world(read_catalog()))
world = root.find("world")
if not any("Sensors" in p.attrib["name"] for p in world.findall("plugin")):
    world.append(
        ET.fromstring(
            '<plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors"><render_engine>ogre2</render_engine></plugin>'
        )
    )
world.append(
    ET.fromstring("""<model name="observer"><static>true</static><pose>0 -7.5 6.7 0 0.713 1.57079633</pose><link name="optical"><sensor name="study" type="camera">
<always_on>true</always_on><update_rate>30</update_rate><topic>/study/rgb</topic>
<camera><horizontal_fov>1.18</horizontal_fov><image><width>960</width><height>540</height><format>R8G8B8</format></image><clip><near>0.1</near><far>100</far></clip></camera>
</sensor></link></model>""")
)
scene = out / "camera.sdf"
ET.ElementTree(root).write(scene)
sp.run(["gz", "sdf", "-k", str(scene)], check=True)
node = Node()
samples = []
stats = []
frames = []


def sec(t):
    return t.sec + 1e-9 * t.nsec


def image(m):
    samples.append([time.monotonic() - t0, sec(m.header.stamp)])
    if len(samples) % 3 == 0 and len(frames) < 65:
        frames.append((m.width, m.height, m.data))


def status(m):
    stats.append(
        [time.monotonic() - t0, sec(m.sim_time), sec(m.real_time), m.real_time_factor]
    )


assert node.subscribe(Image, "/study/rgb", image) and node.subscribe(
    WorldStatistics, "/world/operator_harbor/stats", status
)
t0 = time.monotonic()
with (out / "server.log").open("w") as log, (out / "gpu.csv").open("w") as gpu:
    probe = sp.Popen(
        [
            "nvidia-smi",
            "--query-gpu=timestamp,utilization.gpu,memory.used,power.draw",
            "--format=csv",
            "-lms",
            "500",
        ],
        stdout=gpu,
        stderr=sp.STDOUT,
    )
    try:
        p = sp.Popen(
            [
                "gz",
                "sim",
                "-s",
                "-r",
                "-v",
                "3",
                *([] if mode == "xvfb" else ["--headless-rendering"]),
                "--seed",
                "2026",
                str(scene.resolve()),
            ],
            start_new_session=True,
            stdout=log,
            stderr=sp.STDOUT,
        )
        try:
            while (
                p.poll() is None and len(samples) < 240 and time.monotonic() - t0 < 55
            ):
                time.sleep(0.03)
        finally:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGINT)
            try:
                p.wait(7)
            except sp.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
    finally:
        if probe.poll() is None:
            probe.terminate()
        probe.wait()
node.unsubscribe("/study/rgb")
node.unsubscribe("/world/operator_harbor/stats")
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
(out / "data.json").write_text(
    json.dumps(dict(samples=samples, stats=stats, exit=p.returncode))
)
print(mode, len(samples), len(stats), p.returncode, flush=True)
# Throughput of received images after 30 warm-up frames, not native GUI FPS.
if len(samples) > 60:
    a, b = samples[30], samples[-1]
    print(
        "start",
        samples[0][0],
        "fps",
        (len(samples) - 31) / (b[0] - a[0]),
        "rtf",
        (b[1] - a[1]) / (b[0] - a[0]),
    )
    for i, (w, h, rgb) in enumerate(frames if len(sys.argv) == 3 else frames[:1]):
        Picture.frombytes("RGB", (w, h), rgb).save(out / f"frame{i:03}.png")
else:
    sys.exit(1)
