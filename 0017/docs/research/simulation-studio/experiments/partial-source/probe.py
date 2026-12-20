"""Inject synthetic samples into the pinned, unmodified PR #168 aggregation code."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch


COMMIT = "860eec395b9305b2a1a648e650086529804fe6c8"
SHA256 = {
    "fleet_scene.py": "db640fdb1c0c59e1cea553b32f16ade236428c1c78914120ef79199ede399a6a",
    "fleet_stream.py": "dac34e5f53c5c2d8d9d08f388f84556a84e9e076a82578a4a1119d37ccf06bed",
    "fleet_lesson.py": "96be23e7ef85377e698575e7991e571bf6ab451ce1ceea5ebb48e6611572d7c9",
}
IDS = ("uav", "ugv", "usv")
STEP_NS = 100_000_000


def load_sources(root):
    folder = root.resolve() / "simulation" / "gazebo"
    for filename, digest in SHA256.items():
        if hashlib.sha256((folder / filename).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"Use the unmodified {filename} from {COMMIT}")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(folder))
    try:
        import fleet_stream
        import fleet_lesson
    finally:
        sys.path.pop(0)
    return fleet_stream, fleet_lesson


def check(actual, expected):
    if actual != expected:
        raise AssertionError(f"Expected {expected!r}, got {actual!r}")
    return actual


def new(stream, ids=IDS):
    return stream.Measurements([{"id": k, "name": k} for k in ids])


def add(data, tick, ids):
    for key in ids:
        data.add(tick * STEP_NS, (key, "odom"), (float(tick), 2., 3., 0.1))
        data.add(tick * STEP_NS, (key, "sensor"), (float(tick),))


def take(data, expected_tick=None, ids=IDS):
    frame = data.take()
    if expected_tick is None:
        return check(frame, None)
    check(frame["sim_time_s"], expected_tick / 10)
    check([v["id"] for v in frame["vehicles"]], list(ids))
    for v in frame["vehicles"]:
        check((v["x_m"], v["value"]), (float(expected_tick), float(expected_tick)))
    return frame["sim_time_s"]


def test_join(stream, missing):
    pair = tuple(k for k in IDS if k != missing)
    data = new(stream)
    observations = {}
    add(data, 1, IDS)
    observations["initial_s"] = take(data, 1)
    for tick in (2, 3):
        add(data, tick, pair)
        observations[f"only_two_at_tick_{tick}"] = take(data)
    add(data, 2, [missing])
    observations["delayed_complete_s"] = take(data, 2)
    add(data, 4, IDS)
    observations["recovered_s"] = take(data, 4)
    add(data, 3, [missing])
    observations["late_after_recovery"] = take(data)

    add(data, 5, pair)
    data.add(5 * STEP_NS, (missing, "odom"), (5., 2., 3., 0.1))
    observations["one_sensor_missing"] = take(data)
    data.add(5 * STEP_NS + 1, (missing, "sensor"), (5.,))
    observations["sensor_offset_1ns"] = take(data)
    data.add(5 * STEP_NS, (missing, "sensor"), (5.,))
    observations["sensor_aligned_s"] = take(data, 5)

    data = new(stream)
    for tick in range(1, 42):
        add(data, tick, pair)
        take(data)
    observations["pending_after_41"] = check(len(data.pending), 40)
    add(data, 1, [missing])
    observations["after_eviction"] = take(data)
    add(data, 42, IDS)
    observations["fresh_after_eviction_s"] = take(data, 42)

    control = new(stream, pair)
    add(control, 1, pair)
    observations["pair_configured_from_start_s"] = take(control, 1, pair)
    return observations


def test_watch(stream, lesson, missing):
    """Call only the watch loop, without a transport, UI, subprocesses or real timer."""
    data = new(stream)
    events = []
    clock = SimpleNamespace(ms=0, monotonic=lambda: 10 + clock.ms / 1000)
    steps = iter((0, 1000, 2000, 3000, 4000, 5000, 5010))

    def inject():
        clock.ms = next(steps)
        sec, ms = divmod(clock.ms, 1000)
        data.update_stats(SimpleNamespace(sim_time=SimpleNamespace(sec=sec, nsec=ms * 1_000_000), paused=False))
        ids = IDS if clock.ms == 0 else [key for key in IDS if key != missing]
        add(data, sec * 10, ids)
        return None

    journal = SimpleNamespace(path="mock", send=lambda kind, **fields: events.append(kind))
    commands = SimpleNamespace(read=inject)
    processes = SimpleNamespace(closed=lambda ready: False)
    with patch.object(lesson, "time", clock), patch.object(stream, "time", clock):
        try:
            lesson.watch(journal, commands, processes, None, data, None, gui=False)
        except RuntimeError as err:
            check(clock.ms, 5010)
            check(data.heartbeat, clock.monotonic())
            check(events, ["ready", "frame"])
            if "Нет синхронных показаний" not in str(err):
                raise
            return {"events": events, "synthetic_elapsed_ms": clock.ms, "error": str(err)}
    raise AssertionError("Expected the synchronisation deadline to be exceeded")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="Trusted checkout or Git archive of PR #168")
    stream, lesson = load_sources(parser.parse_args().repo)
    cases = {k: {"join": test_join(stream, k), "watch": test_watch(stream, lesson, k)} for k in IDS}
    print(json.dumps({"reference": COMMIT, "synthetic": True, "missing_by_id": cases},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
