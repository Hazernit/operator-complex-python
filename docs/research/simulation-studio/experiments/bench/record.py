"""Existing synthetic journal -> ROS 2 CDR -> local storage plugin -> offline reader. No DDS."""

import hashlib
import json
import shutil
import statistics
import tempfile
import time
from pathlib import Path

import rosbag2_py as bag
from rclpy.serialization import serialize_message, deserialize_message
from std_msgs.msg import String

if not __debug__:
    raise SystemExit("Assertions required. Unset PYTHONOPTIMIZE and remove -O.")

out = Path("archive")
out.mkdir()
lines = []
for f in sorted(Path("harbor").glob("*/*.jsonl")):
    lines.extend(f.read_text().splitlines())
assert len(lines) == 420
topic = "/study/journal"
ctype = "std_msgs/msg/String"
# Pre-serialize the payloads. Storage timestamps form an artificial 20 Hz
# sequence, independent of the source sessions' simulation clocks.
data = [
    (topic, serialize_message(String(data=x)), 1_000_000_000 + i * 50_000_000)
    for i, x in enumerate(lines)
]
raw = ("\n".join(lines) + "\n").encode()


def write(kind, path):
    if kind == "jsonl":
        path.mkdir()
        (path / "events.jsonl").write_bytes(raw)
        return
    w = bag.SequentialWriter()
    w.open(
        bag.StorageOptions(uri=str(path), storage_id=kind),
        bag.ConverterOptions("cdr", "cdr"),
    )
    w.create_topic(
        bag.TopicMetadata(id=0, name=topic, type=ctype, serialization_format="cdr")
    )
    for t, p, n in data:
        w.write(t, p, n)
    del w


def read(kind, path):
    if kind == "jsonl":
        return (path / "events.jsonl").read_text().splitlines()
    r = bag.SequentialReader()
    r.open(
        bag.StorageOptions(uri=str(path), storage_id=kind),
        bag.ConverterOptions("cdr", "cdr"),
    )
    seq = []
    while r.has_next():
        t, p, n = r.read_next()
        assert (t, p, n) == data[len(seq)]
        seq.append(deserialize_message(p, String).data)
    del r
    return seq


rows = []
kinds = ["mcap", "sqlite3", "jsonl"]
for trial in range(10):
    for k in kinds[trial % 3 :] + kinds[: trial % 3]:
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            path = Path(tmp) / k
            # Reads include CDR decoding for ROS bags. JSON parsing is checked
            # outside the timed section for every format.
            a = time.perf_counter()
            write(k, path)
            b = time.perf_counter()
            values = read(k, path)
            c = time.perf_counter()
            assert values == lines and [json.loads(x) for x in values] == [
                json.loads(x) for x in lines
            ]
            size = sum(x.stat().st_size for x in path.glob("*") if x.is_file())
            rows.append(
                dict(
                    kind=k,
                    trial=trial + 1,
                    write_ms=1000 * (b - a),
                    read_ms=1000 * (c - b),
                    size=size,
                    events=len(values),
                )
            )
            if trial == 0:
                shutil.copytree(path, out / k)
(out / "results.json").write_text(json.dumps(rows, indent=2))
for k in kinds:
    print(
        k,
        {
            key: statistics.median(r[key] for r in rows if r["kind"] == k)
            for key in ["read_ms", "write_ms", "size", "events"]
        },
    )
print("jsonl sha256", hashlib.sha256(raw).hexdigest())
