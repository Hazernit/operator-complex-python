"""Offline Dashboard v1 replay probe. Run from a full checkout with python3 -I -B."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
from contracts.training_v1_adapters import from_route_v1
from operator_stub.models import Point
from operator_stub.recorded_mission import MissionDraft
from operator_stub.recorded_playback import PlaybackEvent as Event

FIXTURE = ROOT / "tests/integration/fixtures/dashboard_lesson.json"
EXPECTED = "d03158516abce9742337bde5c8a5e88f6e61d6237869a8def90f8f806497b787"
PLATFORM = "lesson-usv"


def replay(plan, lesson):
    session = plan.prepare(lesson).transition(Event.START)
    rows = []
    for update in lesson["updates"]:
        session = session.transition(Event.RECORD, sequence=update["sequence"])
        raw, selected = update["vehicle"], session.vehicle
        rows.append({
            "sequence": session.state.sequence, "raw_platform": raw["id"],
            "raw_time": raw["observed_at"], "raw_position": raw["position"],
            "usv_time": selected["observed_at"], "usv_position": selected["position"],
        })
    before = session.state.status.value
    session = session.transition(Event.FINISH)
    doc = from_route_v1(session.route.to_route_v1(), dataset_id="probe",
                        scene_id="illustration", mission_id="plan")
    return rows, {
        "waypoints": doc["waypoints"], "before_finish": before,
        "after_finish": session.state.status.value,
        "static_plan": {k: doc[k] for k in ("status", "waypoint_index", "observed_at")},
    }


def probe():
    raw = FIXTURE.read_bytes()
    if sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("Expected the pinned fixture bytes, including LF line endings")
    lesson = json.loads(raw)
    same = MissionDraft(PLATFORM, (Point(8, 11), Point(8, 11)))
    other = MissionDraft(PLATFORM, (Point(2, 3), Point(4, 5)))
    rows, matching = replay(same, lesson)
    other_rows, unrelated = replay(other, lesson)
    originals = [u for u in lesson["updates"] if u["vehicle"]["id"] == PLATFORM]
    assert [u["sequence"] for u in originals] == [14]
    assert rows == other_rows and [r["sequence"] for r in rows] == [13, 14, 15, 16]
    assert rows[0]["usv_position"] is None
    assert all(r["usv_time"] == originals[0]["vehicle"]["observed_at"]
               and r["usv_position"] == {"x_m": 8, "y_m": 11} for r in rows[1:])
    for result in (matching, unrelated):
        assert (result["before_finish"], result["after_finish"]) == ("RUNNING", "COMPLETED")
        assert all(v is None for v in result["static_plan"].values())

    baseline = same.prepare(lesson)
    repeats = {}
    for kind, x in (("identical", 8), ("conflicting", 97)):
        extra = deepcopy(originals[0])
        extra["vehicle"]["position"]["x_m"] = x
        edited = lesson | {"updates": [*lesson["updates"], extra]}
        equal = same.prepare(edited) == baseline
        assert equal and (extra == originals[0]) == (kind == "identical")
        repeats[kind] = {"sequence": extra["sequence"], "x_m": x, "same_prepared_session": equal}
    assert lesson == json.loads(raw) and FIXTURE.read_bytes() == raw
    return {"fixture_sha256": EXPECTED, "selected": PLATFORM, "updates": rows,
            "matching_xy_twice": matching, "unrelated_xy": unrelated, "appended_repeats": repeats}


if __name__ == "__main__":
    print(json.dumps(probe(), indent=2))
