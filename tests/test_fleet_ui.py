"""Protocol and workspace tests without loading a simulator or platform adapters."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from operator_stub.fleet_session import Stream
from operator_stub.ui import OperatorWindow


class FleetProtocolTests(unittest.TestCase):
    def setUp(self):
        self.stream = Stream()
        self.start = dict(type="starting", session_id="study", schema_version=1, source="simulation",
                          models=[{"id": "uav"}])
        self.ready = dict(type="ready", session_id="study")
        self.vehicle = dict(id="uav", name="Аэросъёмка", sensor="altimeter", unit="м",
                            x_m=1., y_m=0., z_m=2., speed_mps=.3, value=2.)
        self.frame = dict(type="frame", sequence=1, session_id="study", sim_time_s=.5, vehicles=[self.vehicle])

    def test_require_simulated_source_and_strict_order(self):
        for event in (self.ready, self.frame, self.start | {"source": "other"},
                      self.start | {"models": [{"id": "uav"}] * 2}, self.start | {"models": [{"id": "remote"}]}):
            with self.assertRaises(ValueError):
                self.stream.accept(event)
        self.stream.accept(self.start)
        with self.assertRaises(ValueError):
            self.stream.accept(self.frame)
        self.stream.accept(self.ready)
        for override in ({"sequence": True}, {"session_id": "other"}, {"sequence": 2},
                         {"vehicles": []}, {"sim_time_s": float("inf")}):
            with self.assertRaises(ValueError):
                self.stream.accept(self.frame | override)
        self.assertEqual(self.stream.sequence, 0)
        self.stream.accept(self.frame)
        for event in (self.frame, self.frame | {"sequence": 2}):
            with self.assertRaises(ValueError):
                self.stream.accept(event)
        self.stream.accept(dict(type="stopped", session_id="study"))
        with self.assertRaises(ValueError):
            self.stream.accept(self.ready)

    def test_reject_bad_sensor_or_nonfinite_pose_without_advancing(self):
        self.stream.accept(self.start)
        self.stream.accept(self.ready)
        for change in ({"unit": "ft"}, {"sensor": "imu"}, {"id": "ugv"}, {"x_m": True},
                       {"z_m": float("nan")}, {"speed_mps": "0"}):
            with self.assertRaises(ValueError):
                self.stream.accept(self.frame | {"vehicles": [self.vehicle | change]})
        self.assertEqual(self.stream.accept(self.frame), "frame")


class FleetNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        dist = patch("frontend.desktop.recordings_panel.recordings_dist", return_value=Path(folder.name))
        dist.start()
        self.addCleanup(dist.stop)
        self.window = OperatorWindow()
        self.addCleanup(self.window.close)
        self.window.timer.stop()
        self.window.show()
        self.window._set_section("simulation")
        self.window.simulation_page.fleet_button.click()
        self.page = self.window._fleet_page

    def test_open_never_launches_and_stop_does_not_change_mock(self):
        self.assertFalse(self.page.session.active)
        self.assertIs(self.window.pages.currentWidget(), self.page)
        with patch.object(self.window, "_call") as call, patch.object(self.page.session, "stop") as stop:
            self.window.workspace_stop.click()
            stop.assert_called_once()
            call.assert_not_called()
        self.page.back.click()
        self.assertEqual(self.window._active_section, "desktop")
        self.assertIs(self.window.pages.currentWidget(), self.window.native_page)

    def test_missing_dependency_preserves_retry_and_journal(self):
        with patch("operator_stub.fleet_session.LESSON", Path("missing-test-directory")):
            self.page.start_button.click()
        self.assertTrue(self.page.start_button.isEnabled())
        self.assertFalse(self.page.session.active)
        self.assertEqual(self.page.status.text(), "Ошибка")
        self.assertEqual(self.page.values["Данные"].text(), "Нет показаний")
        self.assertGreaterEqual(self.window.simulation_page.journal.rowCount(), 2)
        self.assertTrue(self.page.models.isEnabled())
