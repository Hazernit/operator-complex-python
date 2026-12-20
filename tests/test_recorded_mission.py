"""Integration of the route model, the existing Dashboard client and #153."""

from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
import unittest

from contracts.training_v1_adapters import from_route_v1
from operator_stub.models import Point
from operator_stub.recorded_mission import MissionDraft
from operator_stub.recorded_playback import (
    PlaybackError, PlaybackErrorCode as Error, PlaybackEvent as Event, PlaybackStatus as Status,
)


LESSON = Path(__file__).parent / "integration/fixtures/dashboard_lesson.json"
ROUTE = {
    "format": "operator-stub-route", "version": 1, "coordinate_system": "demo-local",
    "platform_id": "lesson-uav", "points": [{"x": 18.5, "y": 50}, {"x": 22.5, "y": 50}, {"x": 22.5, "y": 50}],
}


class RecordedMissionTests(unittest.TestCase):
    def setUp(self):
        self.lesson = json.loads(LESSON.read_bytes())
        self.plan = MissionDraft.from_route_v1(ROUTE)

    def test_round_trip_retains_order_and_repeated_points_without_inventing_progress(self):
        self.assertEqual(self.plan.points, (Point(18.5, 50), Point(22.5, 50), Point(22.5, 50)))
        self.assertEqual(self.plan.to_route_v1(), ROUTE)
        session = self.plan.prepare(self.lesson).transition(Event.START)
        for update in self.lesson["updates"]:
            session = session.transition(Event.RECORD, sequence=update["sequence"])
        self.assertEqual(session.state.status, Status.RUNNING)
        session = session.transition(Event.FINISH)
        self.assertEqual(session.state.status, Status.COMPLETED)
        document = from_route_v1(session.route.to_route_v1(), dataset_id="lesson", scene_id="room", mission_id="m")
        self.assertEqual(document["platform_id"], self.plan.platform_id)
        self.assertEqual(document["waypoints"], [{"x_m": p.x, "y_m": p.y} for p in self.plan.points])
        for key in ("status", "waypoint_index", "observed_at"):
            self.assertIsNone(document[key])

    def test_draft_can_be_unassigned_or_empty_until_local_preparation(self):
        empty_route = MissionDraft().to_route_v1()
        self.assertNotIn("platform_id", empty_route)
        self.assertEqual(MissionDraft.from_route_v1(empty_route), MissionDraft())
        for draft in (MissionDraft(), replace(self.plan, platform_id=None), replace(self.plan, points=()),
                      replace(self.plan, platform_id="other")):
            with self.subTest(draft=draft), self.assertRaises(ValueError):
                draft.prepare(self.lesson)

    def test_route_limits_match_local_desktop(self):
        points = (Point(0, 0), Point(100, 70)) * 250
        full = replace(self.plan, points=points)
        self.assertEqual(MissionDraft.from_route_v1(full.to_route_v1()), full)
        for point in (Point(-1, 0), Point(100.01, 0), Point(0, 70.001), Point(0, -0.01),
                      Point(True, 0), Point(0, "0"), Point(float("nan"), 0), Point(0, float("inf")), None):
            with self.subTest(point=point), self.assertRaises(ValueError):
                MissionDraft("lesson-uav", (point,))
        for edit in ({"format": "other"}, {"version": 1.0}, {"version": True}, {"coordinate_system": "gps"},
                     {"platform_id": 1}, {"platform_id": " "}, {"platform_id": "\ud800"}, {"points": {}},
                     {"points": [None]}, {"points": [{"x": 1}]}, {"points": [{"x": 1, "y": 1}] * 501}):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                MissionDraft.from_route_v1(ROUTE | edit)

    def test_snapshot_and_full_stream_validated_before_ready(self):
        events = self.lesson["updates"]
        bad_recordings = [None, {}, {"updates": []}, self.lesson | {"updates": None},
                          self.lesson | {"updates": events[1:]}, self.lesson | {"updates": events + [None]}]
        snapshot = self.lesson["snapshot"]
        for edit in ({"schema_version": 2}, {"stream_id": ""}, {"sequence": True},
                     {"vehicles": []}, {"vehicles": snapshot["vehicles"] * 2}):
            bad_recordings.append(self.lesson | {"snapshot": snapshot | edit})
        for edit in ({"stream_id": "other"}, {"type": "resync_required", "reason": "cursor_unavailable"},
                     {"vehicle": None}, {"sequence": False}, {"schema_version": 2}):
            bad_recordings.append(self.lesson | {"updates": events[:-1] + [events[-1] | edit]})
        for edit in ({"id": "unknown"}, {"source": "simulation"}, {"source": "hardware"},
                     {"position": {"x_m": 1}}, {"speed_mps": float("inf")}, {"battery_pct": -1},
                     {"observed_at": "2026-02-31T12:00:00Z"}, {"observed_at": object()}):
            broken = deepcopy(self.lesson)
            broken["updates"][1]["vehicle"].update(edit)  # Another platform is validated too.
            bad_recordings.append(broken)
        for index, recording in enumerate(bad_recordings):
            with self.subTest(case=index), self.assertRaises(ValueError):
                self.plan.prepare(recording)

    def test_other_platforms_advance_global_cursor_without_changing_the_selection(self):
        usv = replace(self.plan, platform_id="lesson-usv").prepare(self.lesson)
        self.assertEqual(usv.state.status, Status.READY)
        self.assertEqual(usv.stream_id, "lesson / A")
        self.assertIsNone(usv.vehicle["observed_at"])
        first = usv.transition(Event.START).transition(Event.RECORD, sequence=13)
        self.assertEqual(first.vehicle, usv.vehicle)
        second = first.transition(Event.RECORD, sequence=14)
        self.assertEqual(second.vehicle, self.lesson["updates"][1]["vehicle"])
        self.assertEqual(second.transition(Event.RECORD, sequence=15).vehicle, second.vehicle)
        self.assertEqual(usv.state.sequence, 12)

    def test_mutation_after_preparation_does_not_change_the_source_or_plan(self):
        route = deepcopy(ROUTE)
        session = MissionDraft.from_route_v1(route).prepare(self.lesson)
        route["points"].clear()
        session.route.to_route_v1()["points"].clear()
        session.vehicle["position"]["x_m"] = 100
        self.lesson["updates"][0]["vehicle"]["position"]["x_m"] = 100
        self.assertEqual(session.route.to_route_v1(), ROUTE)
        self.assertEqual(session.vehicle["position"]["x_m"], 18.5)
        advanced = session.transition(Event.START).transition(Event.RECORD, sequence=13)
        self.assertEqual(advanced.vehicle["position"]["x_m"], 20.25)
        with self.assertRaises(FrozenInstanceError):
            session.state = advanced.state

    def test_duplicate_and_earlier_observations_do_not_extend_the_recording(self):
        updates = self.lesson["updates"]
        reordered = json.loads(json.dumps(updates[0], sort_keys=True))
        repeated = self.lesson | {"updates": [updates[0], *updates, reordered]}
        self.assertEqual(self.plan.prepare(repeated), self.plan.prepare(self.lesson))
        session = self.plan.prepare(repeated).transition(Event.START)
        self.assertEqual(session.state.final_sequence, 16)
        for update in updates:
            session = session.transition(Event.RECORD, sequence=update["sequence"])
        self.assertEqual(session.vehicle, updates[-1]["vehicle"])
        self.assertIs(session.transition(Event.RECORD, sequence=13), session)

    def test_conflicting_repeat_prevents_preparing_a_recorded_mission(self):
        events = self.lesson["updates"]
        repeat = deepcopy(events[1])
        self.assertEqual((repeat["sequence"], repeat["vehicle"]["id"]), (14, "lesson-usv"))
        repeat["vehicle"]["position"]["x_m"] = 97
        # The selected platform is UAV, so a change to an unselected USV must be detected too.
        with self.assertRaisesRegex(ValueError, "Конфликт повторного обновления.*14"):
            self.plan.prepare(self.lesson | {"updates": [*events, repeat]})

    def test_duplicates_must_belong_to_this_recording_and_snapshot(self):
        events = self.lesson["updates"]
        first = self.lesson["snapshot"]["sequence"]
        other = events[0]["vehicle"] | {"id": "not-in-the-snapshot"}
        for stale in (events[0] | {"sequence": first - 1},
                      events[0] | {"sequence": first, "vehicle": other},
                      events[0] | {"vehicle": other}):
            with self.subTest(stale=stale), self.assertRaises(ValueError):
                self.plan.prepare(self.lesson | {"updates": events + [stale]})
        repeated = self.lesson | {"updates": [events[0] | {"sequence": first}, *events]}
        self.assertEqual(self.plan.prepare(repeated), self.plan.prepare(self.lesson))

    def test_replacing_a_session_cannot_detach_the_cursor_from_its_recording(self):
        session = self.plan.prepare(self.lesson)
        for change in ({"_observations": ()}, {"stream_id": "  "}, {"route": MissionDraft()},
                       {"state": replace(session.state, final_sequence=99)}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(session, **change)

    def test_pause_gap_and_early_finish_allow_recovery_without_command_side_effects(self):
        ready = self.plan.prepare(self.lesson)
        running = ready.transition(Event.START)
        paused = running.transition(Event.PAUSE)
        for current, event, number, expected in (
                (ready, Event.RECORD, 13, Error.INVALID_TRANSITION),
                (running, Event.RECORD, 14, Error.OUT_OF_ORDER),
                (running, Event.RECORD, 17, Error.OUTSIDE_RECORDING),
                (running, Event.FINISH, None, Error.INCOMPLETE_RECORDING),
                (paused, Event.RECORD, 13, Error.INVALID_TRANSITION)):
            with self.subTest(expected=expected), self.assertRaises(PlaybackError) as caught:
                current.transition(event, sequence=number)
            self.assertEqual(caught.exception.code, expected)
            self.assertEqual(current.state.sequence, 12)
        restored = paused.transition(Event.RESUME)
        for number in (13, 14, 15, 16):
            restored = restored.transition(Event.RECORD, sequence=number)
        done = restored.transition(Event.FINISH)
        self.assertIs(done.transition(Event.FINISH), done)
        self.assertEqual(done.vehicle, self.lesson["updates"][-1]["vehicle"])

    def test_snapshot_only_and_terminal_events(self):
        ready = self.plan.prepare(self.lesson | {"updates": []})
        running = ready.transition(Event.START)
        for event, expected in ((Event.FAIL, Status.FAILED), (Event.CANCEL, Status.CANCELLED),
                                (Event.FINISH, Status.COMPLETED)):
            with self.subTest(event=event):
                terminal = running.transition(event)
                self.assertEqual(terminal.state.status, expected)
                self.assertIs(terminal.transition(event), terminal)
                self.assertEqual(terminal.vehicle, ready.vehicle)
                with self.assertRaises(PlaybackError) as caught:
                    terminal.transition(Event.START)
                self.assertEqual(caught.exception.code, Error.TERMINAL_STATE)
