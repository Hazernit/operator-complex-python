"""Consolidated Desktop regressions from the two historical beta runs (#18, #33, #51)."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None
else:
    from frontend.desktop.ui import OperatorWindow
    from operator_stub.models import Point
    if __package__:
        from .qt_wait import wait_until
    else:
        from qt_wait import wait_until


@unittest.skipUnless(QApplication, "PySide6-Essentials required for Desktop")
class TechnicalViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["desktop-compatibility"])

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.files = Path(directory.name)
        self.window = OperatorWindow()
        self.addCleanup(self.window.close)
        self.window.timer.stop()
        self.window.set_reduced_motion(True)
        self.window.show()
        self.app.processEvents()

    def fixture(self, rows):
        path = self.files / "Запись контрольная.txt"
        path.write_text("time_s,type,x_m,y_m,heading_deg,angle_deg,range_m\n" + rows,
                        encoding="utf-8")
        return path

    def test_route_version_requires_an_integer_and_keeps_the_previous_plan_on_error(self):
        w = self.window
        path = self.files / "Маршрут.json"
        w.service.set_route(w.selected_id, [Point(10, 10)])
        route = {"format": "operator-stub-route", "coordinate_system": "demo-local",
                 "version": 1, "points": [{"x": 20, "y": 15}]}
        with patch("frontend.desktop.ui.QFileDialog.getOpenFileName", return_value=(str(path), "")), \
                patch("frontend.desktop.ui.QMessageBox.warning") as warning:
            for version in (True, 1.0, "1", None, 2):
                with self.subTest(version=repr(version)):
                    path.write_text(json.dumps(route | {"version": version}), encoding="utf-8")
                    w._load_route()
                    warning.assert_called_once()
                    warning.reset_mock()
                    self.assertEqual(list(w.state.route), [Point(10, 10)])
            path.write_text(json.dumps(route), encoding="utf-8")
            w._load_route()
            warning.assert_not_called()
            self.assertEqual(list(w.state.route), [Point(20, 15)])

    def test_pose_only_file_keeps_position_and_does_not_invent_measurements(self):
        w = self.window
        self.assertTrue(w.load_sensor_file(self.fixture("0,pose,23,17,5,,\n")))
        self.app.processEvents()
        self.assertEqual(w.sensor_table.rowCount(), 0)
        self.assertEqual(w.metric_values["position"].text(), "23.0 / 17.0")
        self.assertEqual(w.metric_values["battery"].text(), "Нет в TXT")
        self.assertTrue(w.scan_notice.isVisible())
        self.assertIn("В записи нет измерений LiDAR и сонара", w.scan_notice.text())
        self.assertIn("Позиция из TXT", w.profile_label.text())
        self.assertNotIn("Миссия:", w.profile_label.text())
        self.assertFalse(w.start_button.isEnabled())
        w._leave_replay()
        self.assertFalse(w.scan_notice.isVisible())
        self.assertIn("Миссия:", w.profile_label.text())

    def test_before_first_scan_is_distinct_from_an_empty_recording(self):
        w = self.window
        path = self.fixture("0,pose,1,1,0,,\n1,pose,1,2,0,,\n1,lidar,,,,0,4\n")
        w.load_sensor_file(path)
        self.assertIn("В текущем кадре нет измерений", w.scan_notice.text())
        w._replays[w.selected_id].seek(1)
        w._refresh()
        self.assertFalse(w.scan_notice.isVisible())
        self.assertEqual(w.sensor_table.rowCount(), 1)
        w._replays[w.selected_id].seek(0)
        w._refresh()
        self.assertTrue(w.scan_notice.isVisible())

    def test_alert_is_ranked_across_fleet_without_replacing_current_mission(self):
        w = self.window
        key = w.selected_id
        other = [s for pid, s in w.service.platforms.items() if pid != key]
        for member, charge in zip(other, (19, 8)):
            next(f for f in member.fields.values() if f.semantic == "battery_percent").value = charge
        w.service.set_route(key, [Point(35, 34)])
        w._mission_action("start_mission")
        w._refresh()
        self.assertIn("Принято", w.command_status.text())
        self.assertIn("Миссия: Выполняется", w.profile_label.text())
        self.assertEqual(w.context_mode.text(), w.metric_values["mode"].text())
        self.assertIn(other[1].info.id, w.alert_summary.text())
        self.assertEqual(w.selected_id, key)
        self.assertNotIn(other[1].info.id, w.profile_label.text())
        w.service.disconnect(key)
        w._refresh()
        self.assertIn("Нет связи", w.profile_label.text())
        self.assertIn("Миссия: Пауза", w.profile_label.text())
        self.assertIn(other[1].info.id, w.alert_summary.text())
        w.service.connect(key)
        w._refresh()
        self.assertNotIn("Миссия: Выполняется", w.profile_label.text())

    def test_summary_survives_stale_data_at_compact_and_full_width(self):
        w = self.window
        self.assertIn("Данные актуальны", w.profile_label.text())
        w.state.telemetry_age_s = 5.0
        w._refresh()
        for size in ((1100, 720), (1280, 800), (1440, 900)):
            with self.subTest(size=size):
                w.resize(*size)
                self.app.processEvents()
                self.assertIn("Данные устарели", w.profile_label.text())
                self.assertIn(w.selected_id, w.alert_summary.text())
                for label in (w.profile_label, w.stop_button):
                    self.assertTrue(label.isVisible())
                    self.assertEqual(label.visibleRegion().boundingRect(), label.rect())
                self.assertGreaterEqual(w.profile_label.height(), w.profile_label.heightForWidth(w.profile_label.width()))

    def test_failed_background_import_keeps_active_pose_only_recording(self):
        w = self.window
        w.load_sensor_file(self.fixture("0,pose,3,7,0,,\n"))
        before = w._replays[w.selected_id]
        bad = self.files / "пустой.txt"
        bad.write_text("", encoding="utf-8")
        with patch("operator_stub.ui.QMessageBox.warning") as warning:
            w._open_sensor_file(bad)
            self.assertTrue(wait_until(lambda: not w._pending_imports))
        warning.assert_called_once()
        self.assertIs(w._replays[w.selected_id], before)
        self.assertIn("В записи нет измерений", w.scan_notice.text())
        self.assertEqual(w.metric_values["position"].text(), "3.0 / 7.0")
        self.assertIn("Ошибка TXT", w.statusBar().currentMessage())
