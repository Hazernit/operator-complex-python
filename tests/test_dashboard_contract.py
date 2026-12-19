"""Replay shared wire examples through the desktop client with no network."""

from datetime import datetime, timezone
import json
from pathlib import Path
import unittest

from operator_stub.dashboard_data import DashboardConnection, DashboardStatus
from operator_stub.dashboard_v1 import DashboardV1Client, StreamCursor, UpdateResult
from operator_stub.models import Point


EXAMPLES = Path(__file__).resolve().parents[1] / "contracts/dashboard/v1/examples"
NOW = datetime(2026, 12, 12, 12, 0, 2, tzinfo=timezone.utc)


def raw(name):
    return (EXAMPLES / f"{name}.json").read_bytes()


class DashboardContractTests(unittest.TestCase):
    def setUp(self):
        self.client = DashboardV1Client()
        self.assertTrue(self.client.accept_snapshot(raw("valid/snapshot")))

    def test_shared_fixture_and_full_replacement(self):
        self.assertEqual(self.client.cursor, StreamCursor("fixture-session", 12))
        first, second, third = self.client.view(NOW).platforms
        self.assertEqual(first.reading.position, Point(18, 50))
        self.assertEqual(second.reading.speed_mps, 0)
        self.assertEqual(third.status, DashboardStatus.EMPTY)
        update = raw("valid/vehicle_update")
        self.assertEqual(self.client.receive(update), UpdateResult.APPLIED)
        self.assertEqual(self.client.receive(update), UpdateResult.IGNORED)
        current = self.client.view(NOW).platforms
        self.assertEqual(current[0].reading.position, Point(20, 50))
        self.assertEqual(current[1:], (second, third))

        message = json.loads(update)
        message["sequence"] = 14
        message["vehicle"].update(position=None, heading_deg=None, speed_mps=0, label="A")
        self.assertEqual(self.client.receive(json.dumps(message)), UpdateResult.APPLIED)
        changed = self.client.view(NOW).platforms[0]
        self.assertEqual(changed.platform.id, first.platform.id)
        self.assertEqual(changed.platform.name, "A")
        self.assertIsNone(changed.reading.position)
        self.assertIsNone(changed.reading.heading_deg)
        self.assertEqual(changed.reading.speed_mps, 0)

    def test_empty_snapshot_and_recording(self):
        empty = raw("valid/snapshot-empty")
        self.assertTrue(self.client.accept_snapshot(empty))
        self.assertEqual(self.client.view(NOW).platforms, ())
        vehicle = json.loads(raw("valid/vehicle"))
        snapshot = dict(json.loads(empty), vehicles=[vehicle])
        self.assertTrue(self.client.accept_snapshot(json.dumps(snapshot)))
        card, = self.client.view(NOW).platforms
        self.assertEqual(card.platform.source, "recording")
        self.assertEqual(card.reading.battery_percent, 0)
        self.assertEqual(card.reading.link_quality_percent, 100)

    def test_bad_messages_leave_previous_values_stale(self):
        for path in sorted((EXAMPLES / "invalid").glob("*.json")):
            with self.subTest(path=path.name):
                self.assertTrue(self.client.accept_snapshot(raw("valid/snapshot")))
                data = path.read_bytes()
                if path.name.startswith("vehicle-"):
                    data = json.dumps(dict(json.loads(raw("valid/vehicle_update")), vehicle=json.loads(data)))
                if path.name.startswith("snapshot-"):
                    self.assertFalse(self.client.accept_snapshot(data))
                else:
                    self.assertEqual(self.client.receive(data), UpdateResult.ERROR)
                view = self.client.view(NOW)
                self.assertIsNone(self.client.cursor)
                self.assertEqual(view.connection, DashboardConnection.ERROR)
                self.assertEqual(view.platforms[0].status, DashboardStatus.STALE)
                self.assertEqual(view.platforms[0].reading.position, Point(18, 50))

    def test_same_id_with_different_labels_invalidates_snapshot(self):
        self.assertFalse(self.client.accept_snapshot(raw("semantic/snapshot-duplicate-id")))
        self.assertIsNone(self.client.cursor)
        self.assertEqual(self.client.view(NOW).connection, DashboardConnection.ERROR)

    def test_gap_and_explicit_resync_require_fresh_snapshot(self):
        for name in ("semantic/vehicle_update-gap", "valid/resync_required"):
            with self.subTest(name=name):
                self.assertTrue(self.client.accept_snapshot(raw("valid/snapshot")))
                self.assertEqual(self.client.receive(raw(name)), UpdateResult.RESYNC)
                self.assertIsNone(self.client.cursor)
                view = self.client.view(NOW)
                self.assertEqual(view.connection, DashboardConnection.DISCONNECTED)
                self.assertEqual(view.platforms[0].status, DashboardStatus.STALE)
                self.assertEqual(view.platforms[0].reading.position, Point(18, 50))
                update = raw("valid/vehicle_update")
                self.assertEqual(self.client.receive(update), UpdateResult.IGNORED)
                self.client.begin_sync()
                restored = json.loads(raw("valid/snapshot"))
                restored["stream_id"] = json.loads(raw(name))["stream_id"]
                restored["sequence"] = 14
                self.assertTrue(self.client.accept_snapshot(json.dumps(restored)))
                following = dict(json.loads(update), stream_id=restored["stream_id"], sequence=15)
                self.assertEqual(self.client.receive(json.dumps(following)), UpdateResult.APPLIED)
                self.assertEqual(self.client.cursor, StreamCursor(restored["stream_id"], 15))
