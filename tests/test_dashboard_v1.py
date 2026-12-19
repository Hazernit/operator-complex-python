from datetime import datetime, timedelta, timezone
import json
import unittest

from operator_stub.dashboard_data import DashboardConnection, DashboardStatus
from operator_stub.dashboard_v1 import DashboardV1Client, StreamCursor, UpdateResult
from operator_stub.models import Point


STREAM = "lesson 1/a"
PLAYBACK_NOW = datetime(2026, 12, 12, 12, 0, 1, tzinfo=timezone.utc)
VEHICLE = {
    "id": "test-1", "label": "Учебная платформа", "source": "fixture",
    "observed_at": "2026-12-12T12:00:00Z", "position": {"x_m": 2, "y_m": 3},
    "heading_deg": 45, "speed_mps": 0.5, "battery_pct": None, "link_pct": None,
}


def snapshot(*vehicles: dict, stream_id: str = STREAM, sequence: int = 12) -> str:
    return json.dumps({
        "schema_version": 1, "stream_id": stream_id, "sequence": sequence, "vehicles": vehicles,
    })


def event(sequence: int, vehicle: dict = VEHICLE, *, stream_id: str = STREAM) -> str:
    return json.dumps({
        "schema_version": 1, "type": "vehicle_update", "stream_id": stream_id,
        "sequence": sequence, "vehicle": vehicle,
    })


class DashboardV1Tests(unittest.TestCase):
    def setUp(self):
        self.client = DashboardV1Client()

    def test_reads_snapshot_and_encodes_subscription_cursor(self):
        missing = dict.fromkeys(("observed_at", "position", "heading_deg", "speed_mps", "battery_pct", "link_pct"))
        third = dict(VEHICLE, id="test-3", source="recording", advanced_field="ignored")
        initial = snapshot(VEHICLE, dict(VEHICLE, **missing) | {"id": "test-2"}, third)
        self.assertTrue(self.client.accept_snapshot(initial.encode()))
        self.assertEqual(self.client.cursor, StreamCursor(STREAM, 12))
        self.assertEqual(
            self.client.cursor.subscription_path,
            "/api/v1/telemetry/live?stream_id=lesson+1%2Fa&after=12",
        )
        view = self.client.view(PLAYBACK_NOW)
        self.assertEqual(view.connection, DashboardConnection.CONNECTED)
        self.assertEqual([card.status for card in view.platforms], [
            DashboardStatus.READY, DashboardStatus.EMPTY, DashboardStatus.READY,
        ])
        self.assertEqual(view.platforms[0].reading.position, Point(2, 3))
        self.assertEqual(view.platforms[2].platform.source, "recording")

    def test_empty_snapshot_is_connected(self):
        self.assertTrue(self.client.accept_snapshot(snapshot(sequence=0)))
        view = self.client.view(PLAYBACK_NOW)
        self.assertEqual(view.connection, DashboardConnection.CONNECTED)
        self.assertEqual(view.status, DashboardStatus.EMPTY)
        self.assertEqual(view.platforms, ())

    def test_reads_compact_legacy_utc_timestamp(self):
        record = dict(VEHICLE, observed_at="20261212T120001.250Z")
        self.assertTrue(self.client.accept_snapshot(snapshot(record)))
        card, = self.client.view(PLAYBACK_NOW).platforms
        self.assertEqual(card.reading.observed_at, PLAYBACK_NOW + timedelta(milliseconds=250))

    def test_updates_are_full_replacements_ordered_by_sequence(self):
        self.client.accept_snapshot(snapshot(VEHICLE, dict(VEHICLE, id="test-2")))
        updated = dict(VEHICLE, label="Новое имя", position=None, heading_deg=None, speed_mps=0, battery_pct=80)
        self.assertEqual(self.client.receive(event(13, updated)), UpdateResult.APPLIED)
        self.assertEqual(self.client.receive(event(12)), UpdateResult.IGNORED)
        self.assertEqual(self.client.receive(event(13)), UpdateResult.IGNORED)
        first, second = self.client.view(PLAYBACK_NOW).platforms
        self.assertEqual(first.platform.name, "Новое имя")
        self.assertIsNone(first.reading.position)
        self.assertIsNone(first.reading.heading_deg)
        self.assertEqual(first.reading.speed_mps, 0)
        self.assertEqual(first.reading.battery_percent, 80)
        self.assertEqual(second.reading.position, Point(2, 3))
        self.assertEqual(self.client.cursor.sequence, 13)

        missing = dict.fromkeys(("observed_at", "position", "heading_deg", "speed_mps", "battery_pct", "link_pct"))
        self.assertEqual(self.client.receive(event(14, dict(VEHICLE, **missing))), UpdateResult.APPLIED)
        self.assertEqual(self.client.view(PLAYBACK_NOW).platforms[0].status, DashboardStatus.EMPTY)

    def test_resync_on_gap_changed_stream_explicit_request_or_unknown_platform(self):
        invalidated = (
            event(14),
            event(13, stream_id="new lesson"),
            json.dumps({
                "schema_version": 1, "type": "resync_required", "stream_id": "new lesson",
                "reason": "cursor_unavailable",
            }),
            event(13, dict(VEHICLE, id="unknown")),
        )
        for raw in invalidated:
            with self.subTest(raw=raw):
                self.assertTrue(self.client.accept_snapshot(snapshot(VEHICLE)))
                self.assertEqual(self.client.receive(raw), UpdateResult.RESYNC)
                self.assertIsNone(self.client.cursor)
                view = self.client.view(PLAYBACK_NOW)
                self.assertEqual(view.connection, DashboardConnection.DISCONNECTED)
                self.assertEqual(view.platforms[0].status, DashboardStatus.STALE)
                self.assertEqual(self.client.receive(event(13)), UpdateResult.IGNORED)

                self.client.begin_sync()
                self.assertEqual(self.client.view(PLAYBACK_NOW).connection, DashboardConnection.LOADING)
                self.assertTrue(self.client.accept_snapshot(snapshot(VEHICLE, stream_id="new lesson", sequence=0)))
                self.assertEqual(self.client.receive(event(1, stream_id="new lesson")), UpdateResult.APPLIED)
                self.assertEqual(self.client.view(PLAYBACK_NOW).platforms[0].status, DashboardStatus.READY)

    def test_disconnect_and_invalid_snapshot_keep_old_values_stale(self):
        self.assertTrue(self.client.accept_snapshot(snapshot(VEHICLE)))
        self.client.connection_lost("Потеря соединения")
        self.assertIsNone(self.client.cursor)
        disconnected = self.client.view(PLAYBACK_NOW)
        self.assertEqual(disconnected.connection, DashboardConnection.DISCONNECTED)
        self.assertEqual(disconnected.platforms[0].status, DashboardStatus.STALE)
        self.client.begin_sync()
        self.assertFalse(self.client.accept_snapshot(snapshot(VEHICLE, VEHICLE)))
        failed = self.client.view(PLAYBACK_NOW)
        self.assertEqual(failed.connection, DashboardConnection.ERROR)
        self.assertEqual(failed.platforms, disconnected.platforms)
        self.assertTrue(self.client.accept_snapshot(snapshot()))
        self.assertEqual(self.client.view(PLAYBACK_NOW).platforms, ())

    def test_rejects_bad_envelopes(self):
        good = json.loads(snapshot(VEHICLE))
        invalid = (
            "[", "[]", json.dumps(good | {"schema_version": True}), json.dumps(good | {"schema_version": 2}),
            snapshot(VEHICLE, sequence=True), snapshot(VEHICLE, sequence=-1), snapshot(VEHICLE, stream_id=" "),
            json.dumps(good | {"vehicles": None}),
        )
        for raw in invalid:
            with self.subTest(raw=raw):
                self.assertFalse(self.client.accept_snapshot(raw))
                self.assertIsNone(self.client.cursor)
                self.assertEqual(self.client.view(PLAYBACK_NOW).status, DashboardStatus.ERROR)

    def test_rejects_invalid_or_partial_updates_without_applying_them(self):
        invalid_records = (
            dict(VEHICLE, battery_pct=True), dict(VEHICLE, source="other"),
            dict(VEHICLE, position={"x_m": 1}), dict(VEHICLE, heading_deg=360),
            dict(VEHICLE, speed_mps=-1), dict(VEHICLE, link_pct=101),
            dict(VEHICLE, speed_mps=float("inf")), dict(VEHICLE, speed_mps=10**400),
            dict(VEHICLE, observed_at="2026-12-12T12:00:00+01:00"),
            dict(VEHICLE, observed_at="2026-12-12 12:00:01.250Z"),
            dict(VEHICLE, observed_at="2026-12-12T12:00Z"),
            dict(VEHICLE, observed_at="2026-12-12T12:00:01,250Z"),
            {key: value for key, value in VEHICLE.items() if key != "link_pct"},
        )
        for vehicle in invalid_records:
            with self.subTest(vehicle=vehicle):
                self.client.accept_snapshot(snapshot(VEHICLE))
                self.assertEqual(self.client.receive(event(13, vehicle)), UpdateResult.ERROR)
                card = self.client.view(PLAYBACK_NOW).platforms[0]
                self.assertEqual(card.status, DashboardStatus.STALE)
                self.assertEqual(card.reading.position, Point(2, 3))
                self.assertIsNone(self.client.cursor)

    def test_freshness_uses_playback_clock_and_configurable_threshold(self):
        client = DashboardV1Client(stale_after=timedelta(seconds=5))
        client.accept_snapshot(snapshot(VEHICLE))
        self.assertEqual(client.view(PLAYBACK_NOW).platforms[0].status, DashboardStatus.READY)
        six_seconds_after_measurement = PLAYBACK_NOW + timedelta(seconds=5)
        self.assertEqual(client.view(six_seconds_after_measurement).platforms[0].status, DashboardStatus.STALE)
        with_unknown_time = dict(VEHICLE, observed_at=None)
        self.assertEqual(client.receive(event(13, with_unknown_time)), UpdateResult.APPLIED)
        self.assertEqual(client.view(PLAYBACK_NOW).platforms[0].status, DashboardStatus.STALE)


if __name__ == "__main__":
    unittest.main()
