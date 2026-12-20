"""Check actual replay positions and compare to logged odometry at matching timestamps."""

import json
import os
import signal
import sqlite3
import subprocess as sp
import time
import uuid
from pathlib import Path

if not __debug__:
    raise SystemExit("Assertions required. Unset PYTHONOPTIMIZE and remove -O.")

os.environ["GZ_PARTITION"] = "oc-log-" + uuid.uuid4().hex
from gz.transport13 import Node
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.odometry_pb2 import Odometry

conn = sqlite3.connect("file:replay/trial/state.tlog?mode=ro", uri=True)
counts = conn.execute(
    "select topics.name,count(*) from messages join topics on topics.id=messages.topic_id group by topics.name"
).fetchall()
xs = {
    int(t): Odometry.FromString(b).pose.position.x
    for t, b in conn.execute(
        'select time_recv,message from messages join topics on topics.id=messages.topic_id where topics.name like "%/odometry"'
    )
}
conn.close()
trace = []


def receive(m):
    for x in m.pose:
        if x.name == "lesson_pendulum":
            trace.append(
                (m.header.stamp.sec * 10**9 + m.header.stamp.nsec, x.position.x)
            )


node = Node()
topics = ["/world/" + n + "/pose/info" for n in ("default", "operator_pendulum")]
for t in topics:
    assert node.subscribe(Pose_V, t, receive)
with open("replay/observe.log", "w") as log:
    p = sp.Popen(
        [
            "gz",
            "sim",
            "-s",
            "-r",
            "-v",
            "3",
            "--playback",
            str(Path("replay/trial").resolve()),
        ],
        start_new_session=True,
        stdout=log,
        stderr=sp.STDOUT,
    )
    try:
        until = time.monotonic() + 9
        while (
            p.poll() is None
            and time.monotonic() < until
            and (not trace or trace[-1][0] < 2450000000)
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
for t in topics:
    node.unsubscribe(t)
# This exact-timestamp check alone cannot show whole-trajectory agreement.
matches = [abs(x - xs[t]) for t, x in trace if t in xs]
print(
    "logged",
    counts,
    "replayed",
    len(trace),
    trace[:2],
    trace[-2:],
    len(matches),
    max(matches, default=None),
)
Path("replay/check.json").write_text(
    json.dumps(dict(counts=counts, logged_x=xs, replayed_x=trace, abs_errors=matches))
)
