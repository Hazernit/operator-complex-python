import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QByteArray, QPoint, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from operator_stub.ui import OperatorWindow
from operator_stub.workspace import SECTIONS


ROOT = Path(__file__).resolve().parents[1]


class UnifiedWorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        patcher = patch('frontend.desktop.recordings_panel.recordings_dist', return_value=Path(scratch.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.settings = QSettings(str(Path(scratch.name) / 'desktop.ini'), QSettings.Format.IniFormat)

    def window(self, settings=None, *, config=None):
        window = OperatorWindow(config, workspace_settings=settings)
        self.addCleanup(window.close)
        window.timer.stop()
        window.set_reduced_motion(True)
        window.show()
        self.app.processEvents()
        return window

    def test_sections_keep_the_selected_platform_and_fit_supported_window_sizes(self):
        window = self.window()
        initial = window.selected_id
        non_native = {'simulation': window.simulation_page, 'settings': window.settings_page,
                      'analytics': window.recordings_page}
        for width, height in ((1280, 800), (1440, 900), (1920, 1080)):
            window.resize(width, height)
            for key, (title, _) in SECTIONS.items():
                with self.subTest(section=key, width=width):
                    button = window.section_buttons[key]
                    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
                    self.app.processEvents()
                    self.assertTrue(button.isVisible())
                    self.assertEqual(button.visibleRegion().boundingRect(), button.rect())
                    self.assertEqual([k for k, item in window.section_buttons.items() if item.isChecked()], [key])
                    self.assertEqual(window.section_title.text(), title)
                    self.assertEqual(window.selected_id, initial)
                    self.assertIs(window.pages.currentWidget(), non_native.get(key, window.native_page))
                    self.assertEqual((window.width(), window.height()), (width, height))
                    origin = window.pages.mapTo(window, QPoint())
                    self.assertLessEqual(origin.x() + window.pages.width(), width)

    def test_restore_preferences_and_fall_back_for_unknown_platform_or_section(self):
        first = self.window(self.settings)
        selected = next(key for key in first.service.platforms if key != first.selected_id)
        first._select_platform(selected)
        first._set_section('simulation')
        first.resize(1280, 800)
        first.close()
        self.assertIsInstance(self.settings.value('workspace/geometry'), QByteArray)
        second = OperatorWindow(workspace_settings=self.settings)
        try:
            self.assertEqual(second.selected_id, selected)
            self.assertEqual(second._active_section, 'simulation')
            self.assertTrue(second._reduced_motion)
        finally:
            second.close()
        self.settings.setValue('workspace/platform', 'removed')
        self.settings.setValue('workspace/section', 'removed')
        third = self.window(self.settings)
        self.assertIn(third.selected_id, third.service.platforms)
        self.assertEqual(third._active_section, 'desktop')

    def test_keyboard_navigation_releases_manual_input_and_keeps_mock_available(self):
        window = self.window()
        window.keyboard_checkbox.setChecked(True)
        window._begin_manual((1, 0))
        control = window.section_buttons['simulation']
        control.setFocus()
        self.assertEqual(window.state.desired_forward, 0)
        QTest.keyClick(control, Qt.Key.Key_Return)
        self.assertEqual(window._active_section, 'simulation')
        QTest.keyClick(control, Qt.Key.Key_W)
        self.assertEqual(window.state.desired_forward, 0)
        desktop = window.section_buttons['desktop']
        desktop.setFocus()
        QTest.keyClick(desktop, Qt.Key.Key_Space)
        self.assertEqual(window._active_section, 'desktop')
        self.assertTrue(window.state.connected)
        window.close()
        self.assertFalse(window.timer.isActive())

    def test_replay_is_kept_when_visiting_read_only_sections(self):
        window = self.window()
        window.load_sensor_file(ROOT / 'examples' / 'lidar-room.txt')
        player = window._replays[window.selected_id]
        window._seek_recording(1)
        before = player.time_s
        window._set_section('analytics')
        self.assertIn('недоступна', window.recordings_page._status.text())
        window._set_section('simulation')
        self.assertIn('недоступна', window.simulation_page.status.text())
        for state, expected in (('loading', 'Загружается'), ('empty', 'Нет данных'), ('error', 'Ошибка')):
            window.simulation_page.show_state(state)
            self.assertEqual(window.simulation_page.status.text(), expected)
        window._set_section('sensors')
        self.assertIs(window._replays[window.selected_id], player)
        self.assertEqual(player.time_s, before)
        self.assertFalse(window.keyboard_checkbox.isEnabled())

    def test_fleet_and_local_map_hold_their_own_view_across_section_changes(self):
        window = self.window()
        window.map.zoom_in()
        local = window.map.zoom
        window._set_section('fleet_map')
        self.assertEqual(window.map.zoom, 1)
        window.map.zoom_in()
        window.map.zoom_in()
        fleet = window.map.zoom
        window._set_section('telemetry')
        self.assertEqual(window.map.zoom, local)
        window._set_section('fleet_map')
        self.assertEqual(window.map.zoom, fleet)

    def test_long_platform_title_wraps_without_covering_the_workspace_or_stop(self):
        config = json.loads((ROOT / 'config' / 'demo_platforms.json').read_text(encoding='utf-8'))
        title = 'Наземная учебная платформа для проверки длинного русского названия в компактном окне'
        config['platforms'][1]['name'] = title
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'fleet.json'
            path.write_text(json.dumps(config, ensure_ascii=False), encoding='utf-8')
            window = self.window(config=path)
            window._select_platform(config['platforms'][1]['id'])
            window.resize(1280, 800)
            self.app.processEvents()
            label = window.context_title
            self.assertEqual(label.text(), title)
            self.assertGreaterEqual(label.height(), label.heightForWidth(label.width()))
            self.assertEqual(window.stop_button.visibleRegion().boundingRect(), window.stop_button.rect())
            self.assertEqual((window.width(), window.height()), (1280, 800))

    def test_replay_controls_fit_at_minimum_width_with_larger_text(self):
        window = self.window()
        window.sensor_page.widget().setStyleSheet(
            'QLabel, QPushButton, QComboBox, QCheckBox { font-size: 19px; }'
        )
        window.load_sensor_file(ROOT / 'examples' / 'lidar-room.txt')
        window.resize(1100, 720)
        window.main_splitter.setSizes([850, 270])
        self.app.processEvents()
        self.app.processEvents()
        self.assertEqual(window.sensor_page.horizontalScrollBar().maximum(), 0)
        viewport = window.sensor_page.viewport()
        for control in (window.load_sensor_button, window.example_choice, window.sensor_example_button,
                        window.return_simulation_button, window.play_button, window.play_speed, window.play_time):
            description = control.accessibleName()
            if not description:
                description = control.text() if hasattr(control, 'text') else type(control).__name__
            self.assertGreaterEqual(control.width(), control.sizeHint().width(), description)
            left = control.mapTo(viewport, QPoint()).x()
            self.assertGreaterEqual(left, 0, description)
            self.assertLessEqual(left + control.width(), viewport.width(), description)
        window.example_choice.setCurrentIndex(1)
        self.assertEqual(window.example_choice.toolTip(), window.example_choice.currentText())
