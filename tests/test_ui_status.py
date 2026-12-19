"""Регрессии операторских статусов в реальных Qt-виджетах без оборудования."""

from __future__ import annotations

from dataclasses import replace
import os
from pathlib import Path
import unittest

os.environ["QT_QPA_PLATFORM"] = "offscreen"

try:
    import PySide6
    from PySide6.QtCore import QCoreApplication, QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
except ImportError:
    QT_AVAILABLE = False
else:
    QT_AVAILABLE = True
    from operator_stub.ui import OperatorWindow

from operator_stub.models import (
    FLIGHT_FLYING, FLIGHT_GROUND, FLIGHT_LANDING, FLIGHT_RETURN, FLIGHT_TAKEOFF,
    MISSION_PAUSED, MISSION_RUNNING, Point,
)
from operator_stub.presentation import profile_for


@unittest.skipUnless(QT_AVAILABLE, "Для проверок GUI нужен PySide6-Essentials")
class UiStatusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        plugins = Path(PySide6.__file__).parent / "Qt" / "plugins"
        if plugins.is_dir():
            QCoreApplication.addLibraryPath(str(plugins))
        cls.app = QApplication.instance() or QApplication(["operator-status-tests"])

    def setUp(self) -> None:
        self.window = OperatorWindow()
        self.window.timer.stop()

    def tearDown(self) -> None:
        self.window.close()
        self.app.processEvents()

    @staticmethod
    def set_metric(state, semantic: str, value) -> None:
        next(field for field in state.fields.values() if field.semantic == semantic).value = value

    def test_unknown_zero_and_disconnected_values_are_distinct(self) -> None:
        window = self.window
        state = window.service.platforms[window.selected_id]
        self.set_metric(state, "battery_percent", None)
        self.set_metric(state, "link_quality_percent", None)
        window._refresh()
        self.assertEqual(window.metric_values["battery"].text(), "Нет данных")
        self.assertEqual(window.metric_values["link"].text(), "Нет данных")

        self.set_metric(state, "battery_percent", 0)
        self.set_metric(state, "link_quality_percent", 0)
        window._refresh()
        self.assertIn("0%", window.metric_values["battery"].text().replace(" ", ""))
        self.assertIn("0%", window.metric_values["link"].text().replace(" ", ""))
        self.assertTrue(window.metric_bars["battery"].isEnabled())

        self.set_metric(state, "battery_percent", 42)
        self.set_metric(state, "link_quality_percent", 63)
        window._refresh()
        self.assertEqual(window.metric_bars["battery"].value(), 42)
        self.assertEqual(window.metric_bars["link"].value(), 63)
        window.service.disconnect(state.info.id)
        window._refresh()
        for key in ("battery", "link"):
            self.assertEqual(window.metric_values[key].text(), "—")
            self.assertFalse(window.metric_bars[key].isEnabled())
        self.assertIn("Отключ", window.metric_values["mode"].text())

    def test_fleet_warning_remains_visible_when_another_platform_is_selected(self) -> None:
        window = self.window
        affected_id = next(platform_id for platform_id in window.service.platforms if platform_id != window.selected_id)
        affected = window.service.platforms[affected_id]
        self.set_metric(affected, "battery_percent", 9)
        window._refresh()
        rows = window.warning_table.rowCount()
        self.assertGreater(rows, 0)
        matching = [
            row for row in range(rows)
            if any(window.warning_table.item(row, column).data(Qt.ItemDataRole.UserRole) == affected_id for column in range(3))
        ]
        self.assertTrue(matching, "Предупреждение другой платформы должно быть видно в общем списке")
        self.assertTrue(any("заряд" in window.warning_table.item(row, 2).text().lower() for row in matching))
        self.assertTrue(window.alert_summary.text())
        count = len(window.service.events)
        window._refresh()
        self.assertEqual(len(window.service.events), count, "Неизменное предупреждение не должно засорять журнал")
        self.set_metric(affected, "battery_percent", 8)
        window._refresh()
        self.assertEqual(len(window.service.events), count, "Колебание значения внутри уровня не создаёт новое событие")
        self.set_metric(affected, "battery_percent", 40)
        window._refresh()
        self.assertGreater(len(window.service.events), count, "Восстановление состояния должно попасть в журнал")

    def test_profile_changes_preserve_shared_controls_and_show_differences(self) -> None:
        window = self.window
        control_ids = tuple(id(control) for control in window.direction_buttons)
        window.service.takeoff("demo-uav", 3)
        window.service.tick(4)
        for platform_id, state in window.service.platforms.items():
            with self.subTest(kind=state.info.kind):
                window._select_platform(platform_id)
                profile = profile_for(state.info.kind)
                self.assertIn(profile.title, window.profile_label.text())
                self.assertIn(profile.environment, window.profile_label.text())
                self.assertIn(profile.limitation, window.profile_details.text())
                self.assertEqual(tuple(id(control) for control in window.direction_buttons), control_ids)
                self.assertTrue(all(control.isEnabled() for control in window.direction_buttons))
                self.assertTrue(window.metric_values["mode"].text())

    def test_uav_flight_panel_follows_flight_phase(self) -> None:
        window = self.window
        window.show()
        window.tabs.setCurrentWidget(window.telemetry)
        window.telemetry.setFocus()
        self.app.processEvents()
        self.assertFalse(window.flight_box.isVisible())
        window._select_platform("demo-uav")
        state = window.state
        self.assertTrue(window.flight_box.isVisible())
        self.assertEqual(window.metric_values["mode"].text(), "На земле")
        self.assertFalse(any(control.isEnabled() for control in window.direction_buttons))
        self.assertFalse(window.land_button.isEnabled())
        window.altitude.setValue(4)
        window._refresh()
        self.assertEqual(window.altitude_button.text(), "Взлёт · 4 м")

        QTest.mouseClick(window.altitude_button, Qt.MouseButton.LeftButton)
        self.assertEqual(state.flight_state, FLIGHT_TAKEOFF)
        self.assertFalse(window.altitude_button.isEnabled())
        window.service.tick(1)
        QTest.keyClick(window.telemetry, Qt.Key.Key_Space)
        self.assertEqual(state.flight_state, FLIGHT_FLYING)
        self.assertTrue(all(control.isEnabled() for control in window.direction_buttons))
        self.assertEqual(window.altitude_button.text(), "Высота · 4 м")

        QTest.mouseClick(window.altitude_button, Qt.MouseButton.LeftButton)
        window.service.tick(4)
        window._refresh()
        self.assertIn("высота 4.0 м", window.flight_info.text())
        self.assertEqual(window.context_mode.text(), "Полёт")
        self.assertNotIn("Взлёт", window.manual_hint.text())
        QTest.mouseClick(window.land_button, Qt.MouseButton.LeftButton)
        self.assertEqual(state.flight_state, FLIGHT_LANDING)
        self.assertFalse(window.land_button.isEnabled())
        self.assertFalse(any(control.isEnabled() for control in window.direction_buttons))

    def test_uav_takeoff_button_matches_battery_threshold(self):
        window = self.window
        window._select_platform("demo-uav")
        for value in (0, 20, 20.1, 85, None):
            with self.subTest(value=value):
                self.set_metric(window.state, "battery_percent", value)
                window._refresh()
                self.assertEqual(window.altitude_button.isEnabled(), value is None or value > 20)

    def test_resume_button_reflects_local_demo_state(self) -> None:
        window = self.window
        window._select_platform("demo-uav")
        state = window.state
        state.connected = True
        state.telemetry_age_s = 0.0
        state.mission_status = MISSION_PAUSED
        for phase in (FLIGHT_GROUND, FLIGHT_TAKEOFF, FLIGHT_RETURN, FLIGHT_LANDING, FLIGHT_FLYING):
            with self.subTest(phase=phase):
                state.flight_state = phase
                window._refresh()
                self.assertEqual(window.pause_button.text(), "Продолжить")
                self.assertEqual(window.pause_button.isEnabled(), phase == FLIGHT_FLYING)
        state.mission_status = MISSION_RUNNING
        window._refresh()
        self.assertEqual(window.pause_button.text(), "Пауза")
        self.assertTrue(window.pause_button.isEnabled())

    def test_theme_keeps_flight_phase_and_compact_position_in_sync(self):
        from frontend.desktop.design import COLORS

        window = self.window
        window.show()
        window._select_platform("demo-uav")
        self.app.processEvents()
        item = window.platform_list.currentItem()
        data = item.data(Qt.ItemDataRole.UserRole + 1)
        self.assertEqual(data["status"], "На земле")
        self.assertEqual(data["color"], COLORS["success"])
        position = window.metric_values["position"]
        self.assertLess(position.font().pixelSize(), window.metric_values["speed"].font().pixelSize())
        self.assertIn(COLORS["text"], position.styleSheet())
        window.service.disconnect("demo-uav")
        window._refresh()
        self.assertIn(COLORS["neutral"], position.styleSheet())
        self.assertEqual(item.data(Qt.ItemDataRole.UserRole + 1)["status"], "Отключено")

    def test_position_metric_is_readable_in_narrow_inspector(self) -> None:
        window = self.window
        window.show()
        for size in ((1100, 720), (1280, 800), (1440, 900), (1920, 1080)):
            window.resize(*size)
            window.main_splitter.setSizes([850, 270])
            self.app.processEvents()
            for x, y in ((23.6, 30.0), (100.0, 70.0), (-1234.5, -6789.0)):
                with self.subTest(size=size, x=x, y=y):
                    window.state.pose.x, window.state.pose.y = x, y
                    window._refresh()
                    self.app.processEvents()
                    self.app.processEvents()
                    label = window.metric_values["position"]
                    self.assertEqual(label.text(), f"{x:.1f} / {y:.1f}")
                    self.assertTrue(label.wordWrap())
                    self.assertTrue(label.parentWidget().rect().contains(label.geometry()),
                                    (label.parentWidget().rect(), label.geometry(), window.inspector.size()))
                    self.assertGreaterEqual(label.height(), label.heightForWidth(label.width()))
                    for part in label.text().split():
                        self.assertLessEqual(label.fontMetrics().horizontalAdvance(part), label.contentsRect().width())

    def test_large_metric_fonts_stay_inside_short_inspector(self):
        window = self.window
        window.setStyleSheet(window.styleSheet() + """
            QLabel#metricCaption { font-size: 15px; }
            QLabel#metricValue { font-size: 27px; }
        """)
        window.show()
        window.resize(1100, 720)
        window.main_splitter.setSizes([850, 270])
        self.app.processEvents()
        window.state.pose.x, window.state.pose.y = -1234.5, -6789.0
        window._refresh()
        self.app.processEvents()
        self.app.processEvents()
        for key in ("battery", "link", "speed", "position"):
            value = window.metric_values[key]
            cell = value.parentWidget()
            for label in (cell.layout().itemAt(0).widget(), value):
                self.assertTrue(cell.rect().contains(label.geometry()), (key, cell.rect(), label.geometry()))
                self.assertGreaterEqual(label.height(), label.heightForWidth(label.width()), key)
        self.assertTrue(window.inspector.rect().contains(window.stop_button.geometry()))

    def test_narrow_recording_controls_and_metric_captions_fit(self) -> None:
        window = self.window
        window.show()
        window.load_sensor_file(Path(__file__).resolve().parents[1] / "examples/lidar-room.txt")
        for size in ((1100, 720), (1440, 900)):
            with self.subTest(size=size):
                window.resize(*size)
                window.main_splitter.setSizes([850, 270])
                self.app.processEvents()
                self.app.processEvents()
                self.assertEqual(window.sensor_page.horizontalScrollBar().maximum(), 0)
                for key in ("battery", "link", "speed", "position"):
                    value = window.metric_values[key]
                    caption = value.parentWidget().layout().itemAt(0).widget()
                    for label in (caption, value):
                        self.assertGreaterEqual(
                            label.height(), label.heightForWidth(label.width()),
                            (key, label.text(), label.size()),
                        )
                    if key in ("battery", "link"):
                        self.assertEqual(value.text(), "Нет в TXT")
                for button in (window.load_sensor_button, window.sensor_example_button, window.return_simulation_button):
                    self.assertGreaterEqual(button.width(), button.sizeHint().width())

    def test_sidebar_switches_single_platform_map_and_preserves_individual_routes(self) -> None:
        window = self.window
        expected = {}
        for platform_id, state in window.service.platforms.items():
            route = [Point(state.pose.x + 5, state.pose.y)]
            window.service.set_route(platform_id, route)
            trail = [(state.pose.x - 1, state.pose.y), (state.pose.x, state.pose.y)]
            window.trails[platform_id].extend(trail)
            expected[platform_id] = (route, trail, state.pose.x, state.pose.y)
        window.show()
        self.app.processEvents()
        for _ in range(2):
            for row in range(window.platform_list.count()):
                item = window.platform_list.item(row)
                platform_id = item.data(Qt.ItemDataRole.UserRole)
                window.platform_list.scrollToItem(item)
                position = window.platform_list.visualItemRect(item).center()
                QTest.mouseClick(window.platform_list.viewport(), Qt.MouseButton.LeftButton, pos=position)
                self.assertEqual(window.selected_id, platform_id)
                self.assertEqual(window.map.selected_id, platform_id)
                self.assertEqual(set(window.map._visible_platforms()), {platform_id})
                route, trail, x, y = expected[platform_id]
                self.assertEqual(window.state.route, route)
                self.assertEqual(list(window.map.trails[platform_id]), trail)
                self.assertEqual((window.state.pose.x, window.state.pose.y), (x, y))

    def test_unavailable_capabilities_disable_corresponding_actions(self) -> None:
        window = self.window
        state = window.service.platforms[window.selected_id]
        window.service.set_route(state.info.id, [Point(30, 30)])
        state.info = replace(state.info, capabilities=())
        window._refresh()
        self.assertTrue(all(not control.isEnabled() for control in window.direction_buttons))
        self.assertFalse(window.keyboard_checkbox.isEnabled())
        for control in (window.start_button, window.pause_button, window.clear_button, window.load_route_button, window.edit_checkbox):
            self.assertFalse(control.isEnabled())
        state.info = replace(state.info, capabilities=("manual", "mission"))
        window._refresh()
        self.assertTrue(all(control.isEnabled() for control in window.direction_buttons))
        self.assertTrue(window.start_button.isEnabled())
        self.assertTrue(window.edit_checkbox.isEnabled())

    def test_disabled_checked_keyboard_does_not_capture_table_keys(self) -> None:
        window = self.window
        window.show()
        window.tabs.setCurrentWidget(window.telemetry)
        window.telemetry.setFocus()
        self.app.processEvents()
        window.keyboard_checkbox.setChecked(True)
        QTest.keyPress(window.telemetry, Qt.Key.Key_W)
        self.assertTrue(window._keys)
        state = window.service.platforms[window.selected_id]
        self.assertGreater(state.desired_forward, 0)

        state.info = replace(state.info, capabilities=())
        window._refresh()
        self.assertTrue(window.keyboard_checkbox.isChecked())
        self.assertFalse(window.keyboard_checkbox.isEnabled())
        self.assertEqual(window._keys, set())
        self.assertEqual(state.desired_forward, 0)
        for key in (Qt.Key.Key_Space, Qt.Key.Key_W):
            with self.subTest(key=key):
                event = QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier)
                self.assertFalse(window.eventFilter(window.telemetry, event))
                QTest.keyClick(window.telemetry, key)
                self.assertEqual(window._keys, set())
        self.assertGreater(window.telemetry.rowCount(), 1)
        window.telemetry.setCurrentCell(0, 0)
        QTest.keyClick(window.telemetry, Qt.Key.Key_Down)
        self.assertEqual(window.telemetry.currentRow(), 1)


if __name__ == "__main__":
    unittest.main()
