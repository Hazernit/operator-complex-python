"""Test-only controller entry point. Detach real Gazebo subscriptions, never fabricate data."""

from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "simulation" / "gazebo"))
import fleet_lesson as lesson
from fleet_scene import SENSORS


def run(*, gap_seconds=(0.6, 5.5, 1.0, 1.0), recovery_seconds=0.6):
    subscribe = lesson.subscribe
    watch = lesson.watch

    def topic(key):
        return f"/operator/{key}/{SENSORS[key]}"

    def start_with_gap(cleanup, data, ros):
        node = subscribe(cleanup, data, ros)
        if not node.unsubscribe(topic("uav")):
            raise RuntimeError("Cannot detach the initial sensor")
        return node

    def disconnect_each(journal, commands, processes, node, data, executor, gui):
        sensor_types = lesson.dependencies(False)[-1]
        cases = zip(("uav", "uav", "ugv", "usv"), ("missing", "stale", "stale", "stale"), gap_seconds)
        key, expected, delay = next(cases)
        since = None
        send = journal.send

        def observe(event, **fields):
            nonlocal key, expected, delay, since
            send(event, **fields)
            if event != "frame" or not key:
                return
            statuses = {v["id"]: v["status"] for v in fields["vehicles"]}
            if statuses[key] != expected:
                return
            now = time.monotonic()
            if since is None:
                since = now
            if now - since < delay:
                return
            since = None
            if expected != "valid":
                print("Restore", key, file=sys.stderr, flush=True)
                if not node.subscribe(sensor_types[key], topic(key), lambda m, k=key: data.sensor(k, m)):
                    raise RuntimeError(f"Cannot restore {key}")
                expected, delay = "valid", recovery_seconds
            else:
                key, expected, delay = next(cases, (None, None, None))
                if key:
                    print("Detach", key, file=sys.stderr, flush=True)
                    if not node.unsubscribe(topic(key)):
                        raise RuntimeError(f"Cannot detach {key}")

        journal.send = observe
        return watch(journal, commands, processes, node, data, executor, gui)

    lesson.subscribe = start_with_gap
    lesson.watch = disconnect_each
    return lesson.main()


if __name__ == "__main__":
    sys.exit(run())
