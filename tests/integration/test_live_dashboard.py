"""Real sockets and the actual Desktop entry, without involving physical platforms."""

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import time

import pytest
from PySide6.QtCore import QEventLoop, QProcess, QTimer
from PySide6.QtWidgets import QApplication

from adapters import MockUAV, MockUGV, MockUSV
from dashboard_test_backend import local_backend
from operator_stub import dashboard_worker
from operator_stub.dashboard_data import (
    DashboardConnection, DashboardData, DashboardReading, DashboardSnapshot, DashboardStatus,
)
from operator_stub.dashboard_live import LiveSource
from operator_stub.models import PlatformInfo, Point
from operator_stub.ui import OperatorWindow


def wait_for(predicate, seconds=8):
    loop = QEventLoop()
    timer = QTimer(interval=10)
    timer.timeout.connect(lambda: loop.quit() if predicate() else None)
    timeout = QTimer(singleShot=True, interval=int(seconds * 1000))
    timeout.timeout.connect(loop.quit)
    timer.start()
    timeout.start()
    if not predicate():
        loop.exec()
    timer.stop()
    timeout.stop()
    assert predicate()


@pytest.fixture
def desktop(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.delenv("OPERATOR_SIMULATION_PYTHON", raising=False)
    app = QApplication.instance() or QApplication([])
    window = OperatorWindow()
    window.show()
    assert window._live_dashboard is None
    window.live_action.trigger()
    app.processEvents()
    try:
        yield window, window._live_dashboard
    finally:
        window.close()
        app.processEvents()


def test_start_stop_restart_and_close_owned_session(desktop):
    window, panel = desktop
    all_views = []
    panel.view_changed.connect(all_views.append)
    for _ in range(2):
        all_views.clear()
        panel.demo.click()
        wait_for(lambda: len([v for v in all_views if v.status == DashboardStatus.READY]) >= 4, 15)
        assert panel.table.rowCount() == 3 and len(panel.map_view.markers) == 3
        assert all(row.status == DashboardStatus.READY for row in all_views[-1].platforms)
        assert len({v.platforms[0].reading.position.x for v in all_views if v.platforms}) > 1
        assert panel.history.model.count() == 3
        assert all(panel.history.tracks.values())
        assert panel.history.table.rowCount() >= 2
        if directory := os.getenv("OPERATOR_QA_SCREENSHOTS"):
            assert panel.grab().save(str(Path(directory) / "dashboard-live.png"))
            panel.views.setCurrentWidget(panel.history)
            assert panel.grab().save(str(Path(directory) / "dashboard-history.png"))
            panel.views.setCurrentWidget(panel.map_view)
        panel.disconnect_button.click()
        assert panel._owned.state() == QProcess.ProcessState.NotRunning
        assert panel._worker is None and not panel.table.rowCount()
        assert not panel.history.tracks and not panel.history.table.rowCount()
    panel.demo.click()
    wait_for(lambda: panel.table.rowCount() == 3)
    window.close()
    assert panel._worker is None and panel._owned.state() == QProcess.ProcessState.NotRunning


def test_history_is_bounded_per_platform_and_does_not_mix_sessions(desktop):
    _, panel = desktop
    panel.views.setCurrentWidget(panel.history)
    history = panel.history
    data = DashboardData()
    now = datetime.now(timezone.utc)
    platforms = (PlatformInfo("a", "Модель", "БПЛА"), PlatformInfo("b", "Модель", "БЭК"))
    data.accept_snapshot(DashboardSnapshot("Демо", platforms, (DashboardReading("b", now, speed_mps=0),)))
    for i in range(1, history.LIMIT + 3):
        stamp = now + timedelta(milliseconds=i)
        assert data.apply_reading(DashboardReading("a", stamp, battery_percent=i))
        panel.view_changed.emit(data.view(stamp))
        panel.view_changed.emit(data.view(stamp))
    assert history.table.rowCount() == history.LIMIT
    assert history.table.item(0, 4).text() == str(history.LIMIT + 2)
    assert history.table.item(history.LIMIT - 1, 4).text() == "3"
    history.model.setCurrentIndex(1)
    assert history.table.rowCount() == 1
    assert history.table.item(0, 1).text() == "—"
    assert history.table.item(0, 3).text() == "0"
    panel.view_changed.emit(data.view(stamp + timedelta(seconds=5)))
    assert history.table.rowCount() == 1 and not panel.map_view.markers
    data.start_loading()
    panel.view_changed.emit(data.view(stamp))
    assert not history.tracks and not history.table.rowCount() and not history.model.count()
    data.accept_snapshot(DashboardSnapshot("Демо", platforms))
    panel.view_changed.emit(data.view(stamp))
    assert history.model.count() == 2 and not any(history.tracks.values())


def test_resync_and_external_server_ownership(desktop):
    window, panel = desktop
    snapshot = json.loads((Path(__file__).parent / "fixtures/dashboard_lesson.json").read_text())["snapshot"]
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    snapshot["vehicles"][0]["observed_at"] = now
    views = []
    panel.view_changed.connect(views.append)
    with local_backend(snapshot) as server:
        panel.port.setValue(server.port)
        panel.connect_button.click()
        wait_for(lambda: any(v.status == DashboardStatus.READY for v in views))
        wait_for(lambda: views[-1].status == DashboardStatus.STALE)
        assert not panel.map_view.markers
        next_snapshot = snapshot | {"stream_id": "new-session", "vehicles": []}
        server.command("change_session", next_snapshot)
        wait_for(lambda: any(v.status == DashboardStatus.EMPTY for v in views))
        assert panel.table.rowCount() == 0
        assert not panel.history.tracks and not panel.history.table.rowCount()
        assert any(v.status == DashboardStatus.DISCONNECTED for v in views)
        panel.close()
        assert server.read_snapshot()[0] == 200 and server.process.is_alive()
        assert not window.isHidden()


def test_three_recorded_sources_in_one_live_dashboard(desktop, monkeypatch):
    """Keep the other rows visible when one recorded source stops sending."""
    checkout = Path(__file__).resolve().parents[2]
    window, panel = desktop
    sources = (MockUAV(), MockUGV(), MockUSV())
    lessons = [json.loads(source.read_recording()) for source in sources]
    identifiers = [source.platform_id for source in sources]
    initial = {
        "schema_version": 1, "stream_id": "triad-lesson", "sequence": 0,
        "vehicles": [lesson["snapshot"]["vehicles"][0] for lesson in lessons],
    }
    updates = [[update["vehicle"] for update in lesson["updates"]] for lesson in lessons]
    expected = {row["id"]: row for row in initial["vehicles"]}

    class LessonClock:
        instant = datetime.fromisoformat(initial["vehicles"][0]["observed_at"])

        @classmethod
        def now(cls, tz):
            return cls.instant.astimezone(tz)

    # Preserve the recorded UTC values. Drive only the freshness clock, leaving
    # the real worker, TCP transport, renderer and Qt dispatch in the test path.
    monkeypatch.setattr(dashboard_worker, "datetime", LessonClock)
    observed = []
    panel.view_changed.connect(observed.append)

    def local_state():
        return [
            (row["id"], row["route"], row["mission_status"], row["waypoint_index"])
            for row in window.service.export_snapshot()["platforms"]
        ]

    unchanged = local_state()
    render_log = []
    ready, empty, stale = DashboardStatus.READY, DashboardStatus.EMPTY, DashboardStatus.STALE
    labels = {ready: "Данные актуальны", empty: "Нет данных", stale: "Данные устарели"}

    def format_cell(value):
        return "—" if value is None else f"{value:g}"

    def confirm_view(phase, states, markers):
        timestamps = [
            datetime.fromisoformat(expected[key]["observed_at"]) if expected[key]["observed_at"] else None
            for key in identifiers
        ]

        def is_current():
            return observed and observed[-1].connection == DashboardConnection.CONNECTED and [
                (item.platform.id, item.status, item.reading.observed_at if item.reading else None)
                for item in observed[-1].platforms
            ] == list(zip(identifiers, states, timestamps, strict=True))

        wait_for(is_current)
        assert observed[-1].status == ready
        assert panel.table.rowCount() == 3 and panel.table.columnCount() == 7
        actual = []
        wanted = []
        for i, item in enumerate(observed[-1].platforms):
            raw = expected[item.platform.id]
            assert item.platform.source == raw["source"]
            position = raw["position"]
            actual.append([panel.table.item(i, column).text() for column in range(7)])
            wanted.append([
                raw["label"], labels[item.status],
                f"{position['x_m']:g} / {position['y_m']:g}" if position else "—",
                *(format_cell(raw[key]) for key in ("heading_deg", "speed_mps", "battery_pct", "link_pct")),
            ])
        assert actual == wanted
        assert panel.map_view.markers == markers
        assert local_state() == unchanged
        render_log.append({
            "phase": phase, "time": LessonClock.instant.isoformat(),
            "platforms": dict(zip(identifiers, [status.value for status in states], strict=True)),
            "rows": actual, "map_labels": [item[0] for item in markers],
        })

    def save_screenshot(name):
        if directory := os.getenv("OPERATOR_QA_SCREENSHOTS"):
            assert panel.grab().save(str(Path(directory) / f"dashboard-triad-{name}.png"))

    with local_backend(initial, checkout) as backend:
        status, content_type, raw = backend.read_snapshot()
        assert status == 200 and content_type == "application/json" and json.loads(raw) == initial
        panel.port.setValue(backend.port)
        panel.connect_button.click()
        confirm_view("initial", (ready, ready, empty), (("БПЛА", Point(18.5, 50)),))
        assert panel.history.model.count() == 3
        save_screenshot("initial")

        def publish(sequence, row):
            LessonClock.instant = datetime.fromisoformat(row["observed_at"])
            # The independent fixtures keep their original sequence numbers.
            # Only the test's combined, read-only stream gets one new cursor.
            backend.command("publish", {
                "schema_version": 1, "type": "vehicle_update",
                "stream_id": initial["stream_id"], "sequence": sequence, "vehicle": row,
            })
            expected[row["id"]] = row

        moved_uav = ("БПЛА", Point(20.25, 50))
        usv_marker = ("БЭК", Point(8, 11))
        publish(1, updates[0][0])
        confirm_view("uav_update", (ready, ready, empty), (moved_uav,))
        publish(2, updates[2][0])
        confirm_view("usv_update", (ready, ready, ready), (moved_uav, usv_marker))
        publish(3, updates[1][0])
        confirm_view("ugv_update", (ready, ready, ready), (moved_uav, usv_marker))

        # At 4 s the most recent UAV observation is older than two seconds.
        # No frame or disconnect is emitted to force it stale.
        LessonClock.instant = datetime.fromisoformat(updates[0][1]["observed_at"])
        confirm_view("uav_stale", (stale, ready, ready), (usv_marker,))
        save_screenshot("stale")
        publish(4, updates[0][1])
        confirm_view("uav_recovered", (ready, ready, ready), (("БПЛА", Point(22.5, 50)), usv_marker))
        assert [len(panel.history.tracks[key]) for key in identifiers] == [3, 2, 1]
        save_screenshot("recovered")

        status, _, raw = backend.read_snapshot()
        assert status == 200 and json.loads(raw) == initial | {
            "sequence": 4, "vehicles": [expected[key] for key in identifiers],
        }
        panel.close()
        assert panel._worker is None and not window.isHidden()
        assert backend.process.is_alive() and backend.read_snapshot()[0] == 200
        assert local_state() == unchanged
    assert backend.exit_code == 0

    if directory := os.getenv("OPERATOR_QA_SCREENSHOTS"):
        (Path(directory) / "dashboard-triad.json").write_text(
            json.dumps(render_log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
        )


def test_unavailable_source_does_not_block_close(desktop):
    window, panel = desktop
    with local_backend({"vehicles": []}) as server:
        panel.port.setValue(server.port)
        server.crash()
    views = []
    panel.view_changed.connect(views.append)
    panel.connect_button.click()
    wait_for(lambda: any(v.status == DashboardStatus.DISCONNECTED for v in views))
    started = time.monotonic()
    window.close()
    assert time.monotonic() - started < 2
    assert panel._worker is None


@pytest.mark.parametrize("port", [0, -1, 65536, True, "localhost", "8000/path"])
def test_endpoint_is_only_a_local_port(port):
    with pytest.raises(ValueError):
        LiveSource(port)
