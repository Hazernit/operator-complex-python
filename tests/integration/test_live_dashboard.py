"""Real sockets and the actual Desktop entry, without involving physical platforms."""

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import time

import pytest
from PySide6.QtCore import QEventLoop, QProcess, QTimer
from PySide6.QtWidgets import QApplication

from dashboard_test_backend import local_backend
from operator_stub.dashboard_data import DashboardData, DashboardReading, DashboardSnapshot, DashboardStatus
from operator_stub.dashboard_live import LiveSource
from operator_stub.models import PlatformInfo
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
