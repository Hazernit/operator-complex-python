"""Verify facts of the proposed synthetic profile without implementing an assessor."""

from copy import deepcopy
from hashlib import sha256
import json
from math import hypot
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from operator_stub.models import Point
from operator_stub.recorded_mission import MissionDraft
from operator_stub.recorded_playback import PlaybackEvent as Event


def clearance(point, rectangle):
    x, y = point
    left, bottom, right, top = rectangle
    return hypot(max(left - x, 0, x - right), max(bottom - y, 0, y - top))


def main():
    profile = json.loads(Path(__file__).with_name("profile.json").read_bytes())
    source = profile["source"]
    raw = (ROOT / source["path"]).read_bytes()
    assert sha256(raw).hexdigest() == source["sha256"]
    lesson = json.loads(raw)
    assert lesson["snapshot"]["stream_id"] == source["stream_id"]
    primary = [event for event in lesson["updates"] if event["vehicle"]["id"] == source["platform_id"]]
    assert len(primary) == 1
    frame, = primary
    assert frame["sequence"] == source["sequence"] and frame["stream_id"] == source["stream_id"]
    vehicle = frame["vehicle"]
    assert (vehicle["source"], vehicle["observed_at"]) == (source["kind"], source["observed_at"])
    assert [vehicle["position"][axis] for axis in ("x_m", "y_m")] == source["position_m"]

    world = profile["world"]
    radius = world["hull_disk_radius_m"]
    waypoint, = profile["required_waypoints"]
    assert source["position_m"] == waypoint["position_m"]
    x, y = waypoint["position_m"]
    left, bottom, right, top = world["bounds_m"]
    assert min(x - left, y - bottom, right - x, top - y) > radius
    distances = {
        "base_clearance_m": clearance((x, y), world["closed_exclusions_m"][0]),
        "E02_clearance_m": clearance((x, y), (7.75, 10.75, 8.25, 11.25)),
        "E03_clearance_m": clearance((x, y), (8.5, 10.5, 9.5, 11.5)),
    }
    assert distances == {"base_clearance_m": 3.0, "E02_clearance_m": 0.0, "E03_clearance_m": radius}
    result = []
    for point in (Point(x, y), Point(1, 1)):
        plan = MissionDraft(source["platform_id"], (point,))
        same = deepcopy(frame)
        repeated = lesson | {"updates": [*lesson["updates"], same]}
        assert plan.prepare(repeated) == plan.prepare(lesson)
        session = plan.prepare(lesson).transition(Event.START)
        displayed = []
        for update in lesson["updates"]:
            session = session.transition(Event.RECORD, sequence=update["sequence"])
            if session.state.sequence >= source["sequence"]:
                assert session.vehicle == vehicle
                displayed.append(session.state.sequence)
        assert displayed == [14, 15, 16]
        final = session.transition(Event.FINISH)
        assert final.state.status.value == "COMPLETED"
        result.append({"unbound_plan": [point.x, point.y], "playback": final.state.status.value,
                       "same_observation_displayed_at": displayed})

    conflict = deepcopy(frame)
    conflict["vehicle"]["position"]["x_m"] = 97
    plan = MissionDraft(source["platform_id"], (Point(x, y),))
    try:
        plan.prepare(lesson | {"updates": [*lesson["updates"], conflict]})
    except ValueError as error:
        assert "sequence=14" in str(error)
    else:
        raise AssertionError("the recording accepted a conflicting primary update")

    print(json.dumps({"profile": profile["proposal"], "approval": profile["approval"],
                      "fixture_sha256": source["sha256"], "primary_frames": len(primary),
                      **distances, "unbound_playback": result, "U02_conflict_rejected": True,
                      "approved_exercise_scoring": "not_run"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
