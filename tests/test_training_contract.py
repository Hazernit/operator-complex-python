"""Exercise the local adapters without a backend, a JSON Schema library, or Qt."""

from datetime import datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from contracts.training_v1_adapters import (
    from_dashboard_vehicle,
    from_route_v1,
    from_sensor_recording,
    from_session_v1,
    to_dashboard_vehicle,
)
from operator_stub.dashboard_v1 import DashboardV1Client, UpdateResult
from operator_stub.models import Point
from operator_stub.sensor_data import load_recording
from operator_stub.service import OperatorService


ROOT = Path(__file__).resolve().parents[1]
CONTEXT = {"dataset_id": "lesson", "scene_id": "classroom"}


def dashboard_example(name: str) -> dict:
    return json.loads((ROOT / f"contracts/dashboard/v1/examples/valid/{name}.json").read_bytes())


class TrainingAdapterTests(unittest.TestCase):
    def test_dashboard_round_trip_preserves_snapshot_update_and_cursor(self):
        def round_trip(vehicle):
            canonical = from_dashboard_vehicle(vehicle, **CONTEXT)
            self.assertIsNone(canonical["elapsed_s"])
            self.assertIsNone(canonical["ranges"])
            with self.assertRaises(ValueError):
                to_dashboard_vehicle(canonical, scene_id="another-scene")
            return to_dashboard_vehicle(canonical, scene_id=CONTEXT["scene_id"])

        snapshot = dashboard_example("snapshot")
        adapted = dict(snapshot, vehicles=[round_trip(vehicle) for vehicle in snapshot["vehicles"]])
        self.assertEqual(adapted, snapshot)
        client = DashboardV1Client()
        self.assertTrue(client.accept_snapshot(json.dumps(adapted)))
        update = dashboard_example("vehicle_update")
        adapted_update = dict(update, vehicle=round_trip(update["vehicle"]))
        self.assertEqual(adapted_update, update)
        self.assertEqual(client.receive(json.dumps(adapted_update)), UpdateResult.APPLIED)
        self.assertEqual(client.cursor.sequence, update["sequence"])

    def test_dashboard_projection_rejects_non_integer_versions(self):
        vehicle = dashboard_example("snapshot")["vehicles"][0]
        telemetry = from_dashboard_vehicle(vehicle, **CONTEXT)
        for version in (True, 1.0, "1", 2):
            with self.subTest(version=repr(version)), self.assertRaises(ValueError):
                to_dashboard_vehicle(telemetry | {"schema_version": version}, scene_id=CONTEXT["scene_id"])

    def test_dashboard_v1_projection_checks_identity_in_both_directions(self):
        vehicle = dashboard_example("snapshot")["vehicles"][0]
        telemetry = from_dashboard_vehicle(vehicle, **CONTEXT)
        for field, value in (("source", "simulation"), ("id", "\u2003"), ("id", "\ud800"), ("id", None)):
            with self.subTest(field=field, value=value):
                with self.assertRaises(ValueError):
                    from_dashboard_vehicle(vehicle | {field: value}, **CONTEXT)
                key = "platform_id" if field == "id" else field
                with self.assertRaises(ValueError):
                    to_dashboard_vehicle(telemetry | {key: value}, scene_id=CONTEXT["scene_id"])

    def test_txt_preserves_acquisition_order_offsets_and_no_return(self):
        for path in sorted((ROOT / "examples").glob("*.txt")):
            with self.subTest(path=path.name):
                recording = load_recording(path)
                args = dict(CONTEXT, platform_id="demo-ugv", label="НРТК")
                documents = list(from_sensor_recording(recording, **args))
                self.assertEqual([doc["elapsed_s"] for doc in documents], [f.time_s for f in recording.frames])
                self.assertTrue(all(doc["observed_at"] is None for doc in documents))
                for doc, frame in zip(documents, recording.frames, strict=True):
                    self.assertEqual(doc["position"], {"x_m": frame.pose.x, "y_m": frame.pose.y})
                    self.assertEqual(len(doc["ranges"]), len(frame.readings))
                    for data, reading in zip(doc["ranges"], frame.readings, strict=True):
                        self.assertEqual(data["range_m"], reading.range_m if reading.hit else None)
                        self.assertEqual(data["max_range_m"], reading.max_range_m)
                        self.assertEqual(data["fov_deg"], reading.fov_deg)
                        self.assertEqual(data["x_offset_m"], reading.x_offset_m)
                        self.assertEqual(data["y_offset_m"], reading.y_offset_m)
                        self.assertEqual(data["yaw_offset_deg"], reading.yaw_offset_deg)
                anchor = datetime.fromisoformat("2026-12-12T15:00:00+03:00")
                anchored = next(from_sensor_recording(recording, **args, time_zero=anchor))
                self.assertEqual(anchored["observed_at"], "2026-12-12T12:00:00Z")
                with self.assertRaises(ValueError):
                    next(from_sensor_recording(recording, **args, time_zero=anchor.replace(tzinfo=None)))

    def test_txt_projects_nonzero_origin_and_wraparound_heading(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sample.txt"
            path.write_text("time_s,type,x_m,y_m,heading_deg\n1.25,pose,0,0,-1e-20\n", encoding="utf-8")
            recording = load_recording(path)
        anchor = datetime.fromisoformat("2026-12-13T02:59:59+03:00")
        document, = from_sensor_recording(recording, **CONTEXT, platform_id="demo-ugv", label="НРТК", time_zero=anchor)
        self.assertEqual(document["observed_at"], "2026-12-13T00:00:00.250000Z")
        self.assertEqual(document["elapsed_s"], 1.25)
        self.assertEqual(document["heading_deg"], 0)
        self.assertEqual(document["ranges"], [])

    def test_v1_session_keeps_recorded_view_separate_and_preserves_input(self):
        service = OperatorService()
        platform_id = "demo-ugv"
        service.connect(platform_id)
        service.set_route(platform_id, [Point(20, 8), Point(20, 8)])
        session = service.export_snapshot()
        session["view"] = {"recordings": {platform_id: {
            "source_file": "sample.txt", "time_s": 0, "pose": {"x": -7, "y": 12, "heading": 0},
        }}}
        before = json.dumps(session, allow_nan=False)
        documents = from_session_v1(session, **CONTEXT)
        self.assertEqual(json.dumps(session, allow_nan=False), before)
        self.assertEqual(from_session_v1(session, **CONTEXT), documents)
        telemetry = {doc["platform_id"]: doc for doc in documents
                     if doc["type"] == "telemetry" and doc["source"] == "fixture"}
        self.assertEqual(telemetry[platform_id]["speed_mps"], 0)
        self.assertIsNone(telemetry[platform_id]["observed_at"])
        self.assertIsNone(telemetry["demo-uav"]["position"])
        self.assertIsNone(telemetry["demo-uav"]["battery_pct"])
        replay, = (doc for doc in documents if doc["source"] == "recording")
        self.assertEqual(replay["position"], {"x_m": -7, "y_m": 12})
        self.assertEqual(replay["elapsed_s"], 0)
        self.assertNotEqual(replay["scene_id"], telemetry[platform_id]["scene_id"])
        self.assertNotIn("source_file", replay)
        system_event, = (doc for doc in documents if doc["type"] == "event" and doc["platform_id"] is None)
        self.assertTrue(system_event["occurred_at"].endswith("Z"))
        self.assertIsNone(system_event["mission_id"])
        self.assertEqual(system_event["event_id"], "event:0")
        mission, = (doc for doc in documents if doc["type"] == "mission" and doc["platform_id"] == platform_id)
        self.assertEqual(mission["waypoints"], [{"x_m": 20, "y_m": 8}] * 2)
        self.assertEqual((mission["status"], mission["waypoint_index"]), ("IDLE", 0))
        with self.assertRaises(ValueError):
            from_session_v1(dict(session, schema_version=2), **CONTEXT)

    def test_v1_route_import_is_a_plan_with_optional_platform_hint(self):
        legacy = {"format": "operator-stub-route", "version": 1, "coordinate_system": "demo-local",
                  "points": [{"x": 0, "y": 10}]}
        args = dict(CONTEXT, mission_id="sample-route")
        plan = from_route_v1(legacy, **args)
        self.assertEqual(plan["waypoints"], [{"x_m": 0, "y_m": 10}])
        self.assertIsNone(plan["platform_id"])
        self.assertIsNone(plan["status"])
        self.assertIsNone(plan["waypoint_index"])
        for edit in ({"version": 2}, {"version": True}, {"coordinate_system": "gps"}, {"points": {}}):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                from_route_v1(legacy | edit, **args)
