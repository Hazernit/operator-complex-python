"""Проверки поведения заглушки без Qt и реального оборудования."""

from __future__ import annotations

import json
import math
from pathlib import Path
import tempfile
import unittest

from operator_stub.adapters.mock import MockAdapter
from operator_stub.models import (
    FLIGHT_FLYING,
    FLIGHT_GROUND,
    FLIGHT_RETURN,
    MISSION_COMPLETED,
    MISSION_PAUSED,
    MISSION_RUNNING,
    Point,
    TEST_DATA_SOURCE,
)
from operator_stub.service import OperatorService


def example_config() -> dict:
    return {
        "schema_version": 1,
        "platforms": [
            {
                "id": "custom-01",
                "name": "Произвольная платформа",
                "kind": "НРТК",
                "initial_pose": {"x": 20, "y": 20, "heading": 0},
                "telemetry_fields": [
                    {"key": "unknown_sensor", "label": "Новый датчик", "unit": "ед.", "value": 42},
                    {"key": "status_text", "label": "Новый статус", "value": "готов"},
                ],
            }
        ],
    }


def uav_with_battery(percent: float) -> MockAdapter:
    return MockAdapter({
        "id": "uav", "name": "БПЛА", "kind": "БПЛА",
        "initial_pose": {"x": 20, "y": 50, "heading": 0},
        "telemetry_fields": [
            {"key": "charge", "label": "Заряд", "unit": "%", "value": percent, "semantic": "battery_percent"},
        ],
    })


class OperatorServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.service = OperatorService()
        # БПЛА до взлёта не принимает команды движения, поэтому общий сценарий — на наземной платформе.
        self.platform_id = "demo-ugv"

    def tick_until(self, service: OperatorService, reached) -> None:
        for _ in range(200):
            if reached():
                return
            service.tick(0.2)
        self.fail("Состояние не достигнуто за 40 с модельного времени")

    def load_config(self, config: dict) -> OperatorService:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "platforms.json"
            path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
            return OperatorService(path)

    def test_all_platform_types_are_test_sources_and_initially_offline(self) -> None:
        self.assertEqual({state.info.kind for state in self.service.platforms.values()}, {"БПЛА", "НРТК", "БЭК"})
        for state in self.service.platforms.values():
            with self.subTest(platform=state.info.id):
                self.assertEqual(state.info.source, TEST_DATA_SOURCE)
                self.assertFalse(state.connected)
                self.assertEqual(state.speed, 0)

    def test_unconfigured_sensor_names_can_be_loaded(self) -> None:
        service = self.load_config(example_config())
        service.connect("custom-01")
        state = service.platforms["custom-01"]
        self.assertEqual(set(state.fields), {"unknown_sensor", "status_text"})
        self.assertEqual(state.fields["unknown_sensor"].label, "Новый датчик")
        self.assertEqual(state.fields["unknown_sensor"].unit, "ед.")
        self.assertEqual(state.fields["unknown_sensor"].value, 42)
        self.assertEqual(state.fields["status_text"].value, "готов")

    def test_example_configuration_is_loadable(self) -> None:
        path = Path(__file__).resolve().parents[1] / "config" / "demo_platforms.json"
        service = OperatorService(path)
        self.assertEqual(len(service.platforms), 3)
        for platform_id in service.platforms:
            service.connect(platform_id)
        service.tick(0.1)
        self.assertTrue(all(state.connected for state in service.platforms.values()))

    def test_offline_platform_does_not_accept_motion_or_mission_start(self) -> None:
        with self.assertRaises(ValueError):
            self.service.set_velocity(self.platform_id, 0.5, 0)
        with self.assertRaises(ValueError):
            self.service.start_mission(self.platform_id)

    def test_disconnect_clears_motion_and_reconnect_does_not_resume_it(self) -> None:
        self.service.connect(self.platform_id)
        self.service.set_velocity(self.platform_id, 0.5, 0)
        self.service.tick(0.1)
        self.service.disconnect(self.platform_id)
        state = self.service.platforms[self.platform_id]
        position = (state.pose.x, state.pose.y, state.pose.heading)
        self.assertEqual(state.speed, 0)
        self.assertEqual((state.desired_forward, state.desired_turn), (0, 0))
        self.service.tick(0.1)
        self.assertEqual((state.pose.x, state.pose.y, state.pose.heading), position)
        self.service.connect(self.platform_id)
        self.service.tick(0.1)
        self.assertEqual((state.pose.x, state.pose.y, state.pose.heading), position)
        self.assertEqual(state.speed, 0)

    def test_expired_manual_command_stops_without_new_input(self) -> None:
        self.service.connect(self.platform_id)
        self.service.set_velocity(self.platform_id, 0.5, 0)
        self.service.tick(1.0)
        state = self.service.platforms[self.platform_id]
        position = (state.pose.x, state.pose.y, state.pose.heading)
        self.assertEqual(state.speed, 0)
        self.service.tick(1.0)
        self.assertEqual((state.pose.x, state.pose.y, state.pose.heading), position)

    def test_motion_of_one_platform_does_not_move_another(self) -> None:
        first_id, second_id = "demo-ugv", "demo-usv"
        self.service.connect(first_id)
        self.service.connect(second_id)
        first = self.service.platforms[first_id]
        second = self.service.platforms[second_id]
        first_position = (first.pose.x, first.pose.y)
        second_position = (second.pose.x, second.pose.y)
        self.service.set_velocity(first_id, 0.5, 0)
        self.service.tick(0.1)
        self.assertNotEqual((first.pose.x, first.pose.y), first_position)
        self.assertEqual((second.pose.x, second.pose.y), second_position)

    def test_pause_holds_position_and_resume_completes_route(self) -> None:
        service = self.load_config(example_config())
        platform_id = "custom-01"
        service.connect(platform_id)
        service.set_route(platform_id, [Point(24, 20)])
        service.start_mission(platform_id)
        service.tick(0.1)
        service.pause_mission(platform_id)
        state = service.platforms[platform_id]
        self.assertEqual(state.mission_status, MISSION_PAUSED)
        position = (state.pose.x, state.pose.y)
        for _ in range(5):
            service.tick(0.1)
        self.assertEqual((state.pose.x, state.pose.y), position)
        service.resume_mission(platform_id)
        for _ in range(300):
            service.tick(0.1)
            if state.mission_status == MISSION_COMPLETED:
                break
        self.assertEqual(state.mission_status, MISSION_COMPLETED)
        self.assertEqual(state.speed, 0)
        self.assertAlmostEqual(state.pose.x, 24, delta=0.6)
        self.assertAlmostEqual(state.pose.y, 20, delta=0.6)

    def test_mission_does_not_restart_after_disconnect(self) -> None:
        self.service.connect(self.platform_id)
        state = self.service.platforms[self.platform_id]
        target_x = 90 if state.pose.x < 50 else 10
        self.service.set_route(self.platform_id, [Point(target_x, state.pose.y)])
        self.service.start_mission(self.platform_id)
        self.service.tick(0.1)
        self.service.disconnect(self.platform_id)
        self.service.connect(self.platform_id)
        position = (state.pose.x, state.pose.y)
        self.service.tick(0.1)
        self.assertNotEqual(state.mission_status, MISSION_RUNNING)
        self.assertEqual((state.pose.x, state.pose.y), position)

    def test_cancel_and_stop_prevent_further_movement(self) -> None:
        self.service.connect(self.platform_id)
        state = self.service.platforms[self.platform_id]
        self.service.set_route(self.platform_id, [Point(50, 35)])
        self.service.start_mission(self.platform_id)
        self.service.cancel_mission(self.platform_id)
        position = (state.pose.x, state.pose.y)
        self.service.tick(0.1)
        self.assertEqual((state.pose.x, state.pose.y), position)
        self.service.set_velocity(self.platform_id, 0.5, 0.2)
        self.service.stop(self.platform_id)
        self.service.tick(0.1)
        self.assertEqual((state.pose.x, state.pose.y), position)
        self.assertEqual(state.speed, 0)

    def test_invalid_route_is_rejected_without_replacing_existing_route(self) -> None:
        valid = [Point(10, 10), Point(20, 20)]
        self.service.set_route(self.platform_id, valid)
        for point in (Point(float("nan"), 1), Point(1, float("inf")), Point(-1, 1), Point(1, 71)):
            with self.subTest(point=point):
                with self.assertRaises(ValueError):
                    self.service.set_route(self.platform_id, [point])
                self.assertEqual(self.service.platforms[self.platform_id].route, valid)

    def test_invalid_manual_input_is_rejected(self) -> None:
        self.service.connect(self.platform_id)
        for forward, turn in ((float("nan"), 0), (0, float("inf")), (1.1, 0), (0, -1.1)):
            with self.subTest(forward=forward, turn=turn):
                with self.assertRaises(ValueError):
                    self.service.set_velocity(self.platform_id, forward, turn)

    def test_uav_flies_only_between_takeoff_and_landing(self) -> None:
        service, uav = self.service, "demo-uav"
        service.connect(uav)
        service.connect("demo-ugv")
        state = service.platforms[uav]
        start_x = state.pose.x
        service.set_route(uav, [Point(30, 50)])
        for rejected in (
            lambda: service.set_velocity(uav, 0.5, 0),
            lambda: service.start_mission(uav),
            lambda: service.set_altitude(uav, 5),
            lambda: service.land(uav),
            lambda: service.takeoff(uav, 1),
            lambda: service.takeoff(uav, float("nan")),
            lambda: service.takeoff("demo-ugv"),
        ):
            with self.assertRaises(ValueError):
                rejected()
        self.assertEqual((state.flight_state, state.altitude), (FLIGHT_GROUND, 0))

        service.takeoff(uav, 6)
        service.tick(1.5)
        service.stop(uav)
        hover = state.altitude
        self.assertEqual(state.flight_state, FLIGHT_FLYING)
        self.assertTrue(0.5 < hover < 5)
        service.tick(1)
        self.assertEqual(state.altitude, hover)

        service.set_altitude(uav, 3)
        self.tick_until(service, lambda: abs(state.altitude - 3) < 0.1)
        service.set_velocity(uav, 0.5, 0)
        service.tick(0.3)
        self.assertGreater(state.pose.x, start_x)
        self.assertEqual(state.fields["demo_altitude"].value, round(state.altitude, 2))

        service.land(uav)
        with self.assertRaises(ValueError):
            service.set_velocity(uav, 0.5, 0)
        self.tick_until(service, lambda: state.flight_state == FLIGHT_GROUND)
        self.assertEqual((state.altitude, state.speed), (0, 0))
        self.assertLess(state.fields["demo_battery"].value, 85)
        self.assertTrue(any("Посадка завершена" in event.message for event in service.events))

    def test_low_battery_pauses_mission_and_brings_uav_back_to_takeoff_point(self) -> None:
        service = OperatorService(adapters=[uav_with_battery(22)])
        service.connect("uav")
        state = service.platforms["uav"]
        service.takeoff("uav", 3)
        self.tick_until(service, lambda: state.flight_state == FLIGHT_FLYING)
        service.set_route("uav", [Point(90, 50)])
        service.start_mission("uav")
        self.tick_until(service, lambda: state.failsafe)
        self.assertEqual((state.flight_state, state.failsafe), (FLIGHT_RETURN, "низкий заряд"))
        self.assertEqual(state.mission_status, MISSION_PAUSED)
        self.assertGreater(state.pose.x, 25)
        self.assertLessEqual(state.fields["charge"].value, 20)
        self.assertTrue(any("низкий заряд" in event.message for event in service.events))
        with self.assertRaises(ValueError):
            service.resume_mission("uav")
        self.tick_until(service, lambda: state.flight_state == FLIGHT_GROUND)
        self.assertLess(math.dist((state.pose.x, state.pose.y), (20, 50)), 0.5)
        with self.assertRaises(ValueError):
            service.takeoff("uav")

    def test_uav_returns_and_lands_on_its_own_after_link_loss(self) -> None:
        service, uav = self.service, "demo-uav"
        service.connect(uav)
        state = service.platforms[uav]
        home = (state.pose.x, state.pose.y)
        service.takeoff(uav, 3)
        self.tick_until(service, lambda: state.flight_state == FLIGHT_FLYING)
        for _ in range(15):
            service.set_velocity(uav, 0.5, 0)
            service.tick(0.2)
        service.disconnect(uav)
        last_known = (state.pose.x, state.pose.y)
        self.assertGreater(math.dist(last_known, home), 3)
        service.tick(1.5)
        self.assertEqual((state.pose.x, state.pose.y), last_known)
        service.connect(uav)
        self.assertEqual((state.flight_state, state.failsafe), (FLIGHT_RETURN, "потеря связи"))
        self.assertLess(math.dist((state.pose.x, state.pose.y), home), math.dist(last_known, home) - 0.5)
        self.assertTrue(any("потеря связи" in event.message for event in service.events))
        self.tick_until(service, lambda: state.flight_state == FLIGHT_GROUND)
        self.assertLess(math.dist((state.pose.x, state.pose.y), home), 0.5)

    def test_session_v1_keeps_flight_telemetry_in_configured_fields(self):
        for config in (None, Path(__file__).resolve().parents[1] / "config/demo_platforms.json"):
            service = OperatorService(config)
            uav = next(s for s in service.platforms.values() if s.info.kind == "БПЛА")
            service.connect(uav.info.id)
            service.takeoff(uav.info.id)
            service.tick(1)
            snapshot = json.loads(json.dumps(service.export_snapshot(), allow_nan=False))
            self.assertEqual(snapshot["schema_version"], 1)
            for platform in snapshot["platforms"]:
                self.assertFalse({"altitude", "flight_state", "failsafe"} & platform.keys())
                fields = platform["fields"]
                if platform["kind"] == "БПЛА":
                    self.assertEqual(fields["demo_flight_state"]["value"], "Взлёт")
                    self.assertEqual(fields["demo_altitude"]["unit"], "м")
                    self.assertEqual(fields["demo_altitude"]["value"], round(uav.altitude, 2))
                else:
                    self.assertFalse({"demo_altitude", "demo_flight_state"} & fields.keys())

    def test_invalid_configuration_is_rejected(self) -> None:
        duplicate_id = example_config()
        duplicate_id["platforms"].append(dict(duplicate_id["platforms"][0]))
        nonfinite_pose = example_config()
        nonfinite_pose["platforms"][0]["initial_pose"]["x"] = float("inf")
        bad_period = example_config()
        bad_period["platforms"][0]["telemetry_fields"][0]["demo"] = {"kind": "wave", "period_s": 0}
        duplicate_field = example_config()
        duplicate_field["platforms"][0]["telemetry_fields"].append(dict(duplicate_field["platforms"][0]["telemetry_fields"][0]))
        unknown_version = example_config()
        unknown_version["schema_version"] = 99
        for config in (duplicate_id, nonfinite_pose, bad_period, duplicate_field, unknown_version):
            with self.subTest(config=config):
                with self.assertRaises(ValueError):
                    self.load_config(config)


if __name__ == "__main__":
    unittest.main()
