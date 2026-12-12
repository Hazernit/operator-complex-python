"""Compare the unmodified Windows release payloads from issue #18."""
import argparse
import json
from pathlib import Path
import sys
import time

import PySide6
from PySide6.QtCore import QCoreApplication, Qt, QTimer, qVersion
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton

from operator_stub import ui
from operator_stub.models import Point
from operator_stub.sensor_data import load_recording

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("fixtures", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
for path in (Path(PySide6.__file__).parent / "plugins", Path(PySide6.__file__).parent / "Qt" / "plugins"):
    if (path / "platforms").exists():
        QCoreApplication.addLibraryPath(str(path))
app = QApplication([])
assert app.platformName() == "windows"
window = ui.OperatorWindow(args.fixtures / "demo_platforms.json")
window.resize(1440, 900)
window.show()
app.processEvents()
window.timer.stop()
observations = {
    "title": window.windowTitle(),
    "python": sys.version.split()[0],
    "qt": qVersion(),
    "pyside": PySide6.__version__,
    "platform": app.platformName(),
    "platform_display": [app.primaryScreen().size().width(), app.primaryScreen().size().height()],
    "device_pixel_ratio": window.devicePixelRatioF(),
    "platforms": {i: state.info.kind for i, state in window.service.platforms.items()},
    "recordings": {},
}

def snapshot(name, widget=window):
    app.processEvents()
    pixmap = widget.grab()
    assert pixmap.save(str(args.output / (name + ".png")))
    return [pixmap.width(), pixmap.height()]

def click(button):
    assert isinstance(button, QPushButton) and button.isVisible() and button.isEnabled(), button.text()
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    app.processEvents()

def table_values(table):
    return [[table.item(r, c).text() if table.item(r, c) else None
             for c in range(table.columnCount())] for r in range(table.rowCount())]

def open_page(page):
    if hasattr(window, "_set_workspace"):
        window._set_workspace("sensors" if page == "sensors" else "telemetry")
    else:
        window.tabs.setCurrentWidget(window.sensor_page if page == "sensors" else window.telemetry)
    app.processEvents()

def wait_until(predicate):
    deadline = time.monotonic() + 8
    while not predicate() and time.monotonic() < deadline:
        app.processEvents()
        QTest.qWait(20)
    assert predicate(), "Timed out waiting for the UI"

assert len(window.service.platforms) == 3
observations["dimensions"] = snapshot("overview")
for platform_id in window.service.platforms:
    window._select_platform(platform_id)
    assert window.selected_id == platform_id and window.map.selected_id == platform_id
window._select_platform(next(i for i, s in window.service.platforms.items() if s.info.kind == "НРТК"))
selected = window.selected_id
state = window.state

for name in ("lidar-room.txt", "sonar-route.txt", "mixed-route.txt"):
    path = args.fixtures / name
    recording = load_recording(path)
    window._open_sensor_file(path)
    wait_until(lambda: selected in window._replays)
    open_page("sensors")
    assert name in window.sensor_source.text()
    rows = table_values(window.sensor_table)
    assert rows and not window.connection_button.isEnabled()
    click(window.play_button)
    assert window._replays[selected].playing
    click(window.stop_button)
    assert not window._replays[selected].playing
    observations["recordings"][name] = {
        "frames": len(recording.frames), "first_frame_rows": len(rows),
        "first_frame_sensors": sorted({row[0] for row in rows}),
        "source_text": window.sensor_source.text(),
        "manual_connection_disabled_during_replay": True,
    }
    if name == "mixed-route.txt":
        snapshot("mixed-route")
        open_page("telemetry")
        recorded_telemetry = table_values(window.telemetry)
        observations["recording_telemetry"] = [
            row for row in recorded_telemetry if any(word in row[0].lower() for word in ("батар", "заряд", "связ", "источник", "происхож"))
        ]
        assert any("Не подменяются симуляцией" in row for row in observations["recording_telemetry"])
        snapshot("recording-telemetry")
        open_page("sensors")
    click(window.return_simulation_button)
    assert selected not in window._replays

pose_only = args.output / "pose-only.txt"
pose_only.write_text(
    "time_s,type,x_m,y_m,heading_deg,angle_deg,range_m,fov_deg,max_range_m,x_offset_m,y_offset_m,yaw_offset_deg\n"
    "0.000,pose,24,18,0,,,,,,,\n", encoding="utf-8")
window._open_sensor_file(pose_only)
wait_until(lambda: selected in window._replays)
open_page("sensors")
observations["pose_only_sensor_rows"] = window.sensor_table.rowCount()
assert window.sensor_table.rowCount() == 0
assert "pose-only.txt" in window.sensor_source.text()
snapshot("no-measurements")
click(window.return_simulation_button)

dialogs = []
def capture_warning():
    dialog = app.activeModalWidget()
    if isinstance(dialog, QMessageBox):
        dialogs.append(dialog.text())
        snapshot("bad-recording", dialog)
        dialog.accept()
warning_timer = QTimer()
warning_timer.timeout.connect(capture_warning)
warning_timer.start(25)
empty = args.output / "empty.txt"
empty.write_bytes(b"")
window._open_sensor_file(empty)
wait_until(lambda: bool(dialogs))
warning_timer.stop()
assert selected not in window._replays
observations["empty_file_message"] = dialogs[0]
observations["source_after_error"] = window.sensor_source.text()

if hasattr(window, "_set_workspace"):
    window._set_workspace("map")
window.control_tabs.setCurrentIndex(1)
window.service.set_route(selected, [Point(state.pose.x + 10, state.pose.y)])
window._refresh()
click(window.start_button)
assert state.mission_status == "RUNNING"
click(window.stop_button)
assert state.mission_status == "PAUSED"
click(window.pause_button)
assert state.mission_status == "RUNNING"
click(window.connection_button)
assert not state.connected and state.mission_status == "PAUSED"
snapshot("offline")
observations["offline_alerts"] = table_values(window.warning_table)
assert any("Источник отключён" in str(row) and "не актуальны" in str(row)
           for row in observations["offline_alerts"])
assert len(state.route) == 1
click(window.connection_button)
assert state.connected and state.mission_status == "PAUSED"
assert len(state.route) == 1
observations["route"] = "start, STOP pauses, disconnect pauses, reconnect does not restart"
window.close()
(args.output / "observations.json").write_text(json.dumps(observations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
