from datetime import datetime, timedelta, timezone
import unittest

from operator_stub.dashboard_data import (
    DashboardData,
    DashboardReading,
    DashboardSnapshot,
    DashboardSource,
    DashboardStatus,
    FixtureDashboardSource,
)
from operator_stub.models import PlatformInfo, Point


NOW = datetime(2026, 12, 12, tzinfo=timezone.utc)
UAV = PlatformInfo("fixture-uav", "Учебный БПЛА", "БПЛА", capabilities=())
UGV = PlatformInfo("fixture-ugv", "Учебный НРТК", "НРТК", capabilities=())
USV = PlatformInfo("fixture-usv", "Учебный БЭК", "БЭК", capabilities=())


def reading(platform: PlatformInfo, seconds: int = 0, **values) -> DashboardReading:
    return DashboardReading(platform.id, NOW + timedelta(seconds=seconds), **values)


class DashboardDataTests(unittest.TestCase):
    def setUp(self):
        self.data = DashboardData()

    def test_fixture_snapshot_and_updates_keep_platforms_independent(self):
        initial_uav = reading(UAV, position=Point(10, 30), heading_deg=90, speed_mps=2)
        initial_ugv = reading(UGV, position=Point(5, 6), battery_percent=76)
        update_uav = reading(UAV, 1, position=Point(12, 30), heading_deg=100)
        update_usv = reading(USV, 2, position=Point(10, 15), link_quality_percent=82)
        source: DashboardSource = FixtureDashboardSource(
            (UAV, UGV, USV), (initial_uav, initial_ugv), (update_uav, update_usv),
        )

        self.assertEqual(self.data.view(NOW).status, DashboardStatus.LOADING)
        self.data.accept_snapshot(source.initial_snapshot())
        initial = self.data.view(NOW)
        self.assertIn("локальные фикстуры", initial.source_label)
        self.assertEqual(initial.status, DashboardStatus.READY)
        self.assertEqual([card.platform for card in initial.platforms], [UAV, UGV, USV])
        self.assertEqual(initial.platforms[2].status, DashboardStatus.EMPTY)
        self.assertIsNone(initial.platforms[2].reading)

        for sample in source.updates():
            self.assertTrue(self.data.apply_reading(sample))

        view = self.data.view(NOW + timedelta(seconds=3))
        self.assertEqual(view.status, DashboardStatus.READY)
        self.assertEqual(
            [card.status for card in view.platforms],
            [DashboardStatus.READY, DashboardStatus.STALE, DashboardStatus.READY],
        )
        self.assertEqual([card.reading for card in view.platforms], [update_uav, initial_ugv, update_usv])
        self.assertIsNone(view.platforms[0].reading.speed_mps)

    def test_empty_snapshot_and_missing_metrics_are_distinct_from_zero(self):
        self.data.accept_snapshot(DashboardSnapshot("Фикстуры", ()))
        self.assertEqual(self.data.view(NOW).status, DashboardStatus.EMPTY)
        self.assertEqual(self.data.view(NOW).platforms, ())

        self.data.accept_snapshot(DashboardSnapshot("Фикстуры", (UAV,)))
        self.assertTrue(self.data.apply_reading(reading(UAV, battery_percent=0)))
        self.assertEqual(self.data.view(NOW).platforms[0].reading.battery_percent, 0)
        self.assertEqual(self.data.view(NOW).status, DashboardStatus.READY)

        self.assertTrue(self.data.apply_reading(reading(UAV, 1)))
        empty = self.data.view(NOW + timedelta(seconds=1))
        self.assertEqual(empty.status, DashboardStatus.EMPTY)
        self.assertEqual(empty.platforms[0].status, DashboardStatus.EMPTY)
        self.assertIsNone(empty.platforms[0].reading)
        self.assertFalse(self.data.apply_reading(reading(UAV, battery_percent=100)))

    def test_disconnect_marks_last_values_stale_and_reconnect_replaces_snapshot(self):
        initial_uav = reading(UAV, position=Point(4, 8))
        self.data.accept_snapshot(DashboardSnapshot("Фикстуры", (UAV, UGV), (initial_uav,)))
        self.data.set_error("Источник отключён")

        lost = self.data.view(NOW)
        self.assertEqual(lost.status, DashboardStatus.ERROR)
        self.assertEqual(lost.error, "Источник отключён")
        self.assertEqual(lost.platforms[0].status, DashboardStatus.STALE)
        self.assertEqual(lost.platforms[0].reading, initial_uav)
        self.assertEqual(lost.platforms[1].status, DashboardStatus.EMPTY)
        self.assertFalse(self.data.apply_reading(reading(UAV, 1, battery_percent=90)))

        self.data.start_loading()
        loading = self.data.view(NOW)
        self.assertEqual(loading.status, DashboardStatus.LOADING)
        self.assertEqual(loading.platforms[0].status, DashboardStatus.STALE)
        self.assertIsNone(loading.error)

        current = reading(UGV, 2, position=Point(5, 8))
        self.data.accept_snapshot(DashboardSnapshot("Фикстуры", (UGV, USV), (current,)))
        connected = self.data.view(NOW + timedelta(seconds=2))
        self.assertEqual(connected.status, DashboardStatus.READY)
        self.assertEqual([card.platform for card in connected.platforms], [UGV, USV])
        self.assertEqual(connected.platforms[0].reading, current)
        self.assertIsNone(connected.error)

    def test_ignores_delayed_duplicate_and_unknown_updates(self):
        newest = reading(UAV, 3, battery_percent=63)
        self.data.accept_snapshot(DashboardSnapshot("Фикстуры", (UAV, UGV), (newest,)))

        self.assertFalse(self.data.apply_reading(reading(UAV, 3, battery_percent=77)))
        self.assertFalse(self.data.apply_reading(reading(UAV, 1, battery_percent=90)))
        self.assertFalse(self.data.apply_reading(reading(USV, 4, battery_percent=90)))
        older_other_platform = reading(UGV, 2, battery_percent=42)
        self.assertTrue(self.data.apply_reading(older_other_platform))
        self.assertEqual(
            [card.reading for card in self.data.view(NOW + timedelta(seconds=3)).platforms],
            [newest, older_other_platform],
        )

    def test_invalid_snapshots_leave_current_state_intact(self):
        sample = reading(UAV, position=Point(8, 4))
        self.data.accept_snapshot(DashboardSnapshot("Фикстуры", (UAV,), (sample,)))
        current = self.data.view(NOW)

        for invalid in (
            DashboardSnapshot("Повтор платформы", (UAV, UAV)),
            DashboardSnapshot("Повтор данных", (UAV,), (sample, sample)),
            DashboardSnapshot("Неизвестная платформа", (UGV,), (sample,)),
        ):
            with self.subTest(source=invalid.source_label):
                with self.assertRaises(ValueError):
                    self.data.accept_snapshot(invalid)
                self.assertEqual(self.data.view(NOW), current)

    def test_invalid_readings_are_rejected(self):
        for values in (
            {"position": Point(float("inf"), 1)},
            {"position": (1, 2)},
            {"heading_deg": float("nan")},
            {"speed_mps": 10**400},
            {"battery_percent": True},
            {"battery_percent": -1},
            {"link_quality_percent": 101},
        ):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    reading(UAV, **values)
        with self.assertRaisesRegex(ValueError, "часовой пояс"):
            DashboardReading(UAV.id, NOW.replace(tzinfo=None), battery_percent=70)
        with self.assertRaisesRegex(ValueError, "идентификатор"):
            DashboardReading(" ", NOW, battery_percent=70)

    def test_freshness_uses_observation_time_in_utc(self):
        local = NOW.astimezone(timezone(timedelta(hours=3)))
        sample = DashboardReading(UAV.id, local, speed_mps=0)
        self.assertIs(sample.observed_at.tzinfo, timezone.utc)
        self.data.accept_snapshot(DashboardSnapshot("Фикстуры", (UAV,), (sample,)))

        self.assertEqual(self.data.view(NOW - timedelta(seconds=1)).status, DashboardStatus.STALE)
        self.assertEqual(self.data.view(NOW + timedelta(seconds=2)).status, DashboardStatus.READY)
        self.assertEqual(self.data.view(NOW + timedelta(seconds=2, microseconds=1)).status, DashboardStatus.STALE)


if __name__ == "__main__":
    unittest.main()
