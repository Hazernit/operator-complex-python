"""Fresh observers for each partition. Run from a directory with pendulum.sdf."""

import json
import os
import signal
import subprocess as sp
import sys
import time
import uuid
from pathlib import Path

if not __debug__:
    raise SystemExit("Assertions required. Unset PYTHONOPTIMIZE and remove -O.")

if len(sys.argv) == 1:
    dest = Path("pendulum")
    dest.mkdir()
    for i in range(1, 11):
        for ms in [4, 2] if i % 2 else [2, 4]:
            sp.run([sys.executable, __file__, str(ms), str(i)], check=True)
    sys.exit()
os.environ["GZ_PARTITION"] = "oc-physics-" + uuid.uuid4().hex
from gz.transport13 import Node
from gz.msgs10.odometry_pb2 import Odometry
from gz.msgs10.world_stats_pb2 import WorldStatistics

ms, i = map(int, sys.argv[1:])
stem = Path("pendulum") / f"gz-{ms}-{i:02}"
sdf = stem.parent / f"{ms}ms.sdf"
sdf.write_text(
    Path("pendulum.sdf")
    .read_text()
    .replace("0.004</max_step_size>", f"{ms / 1000}</max_step_size>")
)
node = Node()
samples = []
stats = []


def sec(t):
    return t.sec + 1e-9 * t.nsec


def odom(m):
    samples.append(
        [
            sec(m.header.stamp),
            m.pose.position.x,
            m.pose.position.z,
            time.monotonic() - t0,
        ]
    )


def status(m):
    stats.append(
        [
            sec(m.sim_time),
            sec(m.real_time),
            m.real_time_factor,
            m.iterations,
            time.monotonic() - t0,
        ]
    )


topic = "/model/lesson_pendulum/odometry"
world = "/world/operator_pendulum/stats"
assert node.subscribe(Odometry, topic, odom) and node.subscribe(
    WorldStatistics, world, status
)
t0 = time.monotonic()
with stem.with_suffix(".log").open("w") as log:
    p = sp.Popen(
        ["gz", "sim", "-s", "-r", "--seed", "2026", str(sdf.resolve())],
        start_new_session=True,
        stdout=log,
        stderr=sp.STDOUT,
    )
    try:
        while (
            p.poll() is None
            and (not samples or samples[-1][0] < 5.3)
            and time.monotonic() - t0 < 17
        ):
            time.sleep(0.02)
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGINT)
        try:
            p.wait(7)
        except sp.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
node.unsubscribe(topic)
node.unsubscribe(world)
assert len(stats) > 10 and len(samples) >= 40, (p.returncode, len(samples), len(stats))
info = dict(run=i, ms=ms, odom=samples, stats=stats, exit=p.returncode)
stem.with_suffix(".json").write_text(json.dumps(info))
print(stem, len(samples), len(stats), samples[0], stats[-1], p.returncode, flush=True)
