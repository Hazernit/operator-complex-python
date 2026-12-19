"""Contrast checks for the shared native Khokhloma theme."""
import unittest

from frontend.desktop.design import COLORS, STYLE
from operator_stub.map_widget import MapWidget


def _luminance(hex_color):
    channels = [int(hex_color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in channels]
    return sum(value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


def _contrast(first, second):
    light, dark = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


class DesktopThemeTests(unittest.TestCase):
    def test_text_and_controls_are_readable_in_the_native_theme(self):
        for foreground, background in (
            ('text', 'canvas'), ('text', 'surface'), ('text', 'alternate'), ('muted', 'sidebar'),
            ('muted', 'surface'), ('accent_strong', 'accent_soft'), ('on_action', 'action'),
            ('on_action', 'action_hover'), ('success', 'success_soft'), ('warning', 'warning_soft'),
            ('danger', 'danger_soft'), ('info', 'info_soft'),
        ):
            with self.subTest(foreground=foreground, background=background):
                self.assertGreaterEqual(_contrast(COLORS[foreground], COLORS[background]), 4.5)
        self.assertGreaterEqual(_contrast(COLORS['control'], COLORS['surface']), 3)
        self.assertGreaterEqual(_contrast(COLORS['accent_strong'], COLORS['surface']), 3)

    def test_both_window_types_and_the_map_use_the_shared_palette(self):
        self.assertIn(f"QMainWindow, QWidget#workspace {{ background: {COLORS['canvas']}; }}", STYLE)
        self.assertIn(f"alternate-background-color: {COLORS['alternate']}", STYLE)
        self.assertEqual(MapWidget.ACCENT, COLORS['accent'])
        for color in (*MapWidget.PLATFORM_COLORS.values(), COLORS['track'], COLORS['lidar'], COLORS['sonar']):
            with self.subTest(color=color):
                self.assertGreaterEqual(_contrast(color, COLORS['map']), 3)
