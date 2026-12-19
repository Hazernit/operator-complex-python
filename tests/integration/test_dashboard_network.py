from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
from websockets.exceptions import ConnectionClosedError, ConnectionClosedOK

from dashboard_test_backend import TIMEOUT, local_backend
from operator_stub.dashboard_data import DashboardConnection, DashboardStatus
from operator_stub.dashboard_v1 import DashboardV1Client, StreamCursor, UpdateResult
from operator_stub.dashboard_v2 import DashboardV2Client
from operator_stub.models import Point


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).with_name("fixtures") / "dashboard_lesson.json"
PLAYBACK_NOW = datetime(2026, 12, 12, 12, 0, 2, tzinfo=timezone.utc)


@pytest.fixture
def lesson():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def backend_cases():
    cases = [pytest.param(None, id="reference")]
    if checkout := os.environ.get("OPERATOR_INTEGRATION_BACKEND_ROOT"):
        root = Path(checkout).resolve()
        if not (root / "backend" / "live.py").is_file():
            raise ValueError(f"No project Backend with live WebSocket in {root}")
        cases.append(pytest.param(root, id="project"))
    return cases


@pytest.fixture(params=backend_cases())
def backend_checkout(request):
    return request.param


@pytest.fixture
def dashboard(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", os.environ.get("QT_QPA_PLATFORM", "offscreen"))
    from PySide6.QtWidgets import QApplication

    from operator_stub.dashboard_fixture import DashboardFixtureWindow

    app = QApplication.instance() or QApplication([])
    window = DashboardFixtureWindow()
    window.show()
    try:
        yield app, window
    finally:
        window.close()
        app.processEvents()


def synchronize(backend, client):
    client.begin_sync()
    status, content_type, body = backend.read_snapshot()
    assert status == 200 and content_type == "application/json"
    assert client.accept_snapshot(body)
    snapshot = json.loads(body)
    assert client.cursor == StreamCursor(snapshot["stream_id"], snapshot["sequence"])
    return snapshot


def receive_event(websocket, client, event, result=UpdateResult.APPLIED):
    raw = websocket.recv(timeout=TIMEOUT)
    assert isinstance(raw, str)
    decoded = json.loads(raw)
    assert decoded == event
    assert client.receive(raw) is result
    return decoded


def assert_view_records(view, expected):
    assert [card.platform.id for card in view.platforms] == [row["id"] for row in expected]
    for card, row in zip(view.platforms, expected, strict=True):
        assert card.platform.name == row["label"]
        assert card.platform.source == row["source"]
        if all(row[field] is None for field in ("position", "heading_deg", "speed_mps", "battery_pct", "link_pct")):
            assert card.status is DashboardStatus.EMPTY
            assert card.reading is None
            continue
        reading = card.reading
        assert reading.platform_id == row["id"]
        assert reading.observed_at == datetime.fromisoformat(row["observed_at"])
        assert reading.observed_at.tzinfo is timezone.utc
        position = row["position"]
        assert reading.position == (Point(position["x_m"], position["y_m"]) if position else None)
        assert reading.heading_deg == row["heading_deg"]
        assert reading.speed_mps == row["speed_mps"]
        assert reading.battery_percent == row["battery_pct"]
        assert reading.link_quality_percent == row["link_pct"]


def render_rows(dashboard, view):
    app, window = dashboard
    window.view_changed.emit(view)
    app.processEvents()
    table = window.table
    return [
        [table.item(row, column).text() for column in range(table.columnCount())]
        for row in range(table.rowCount())
    ]


def test_rest_replay_live_and_qt_rendering(lesson, dashboard, backend_checkout):
    initial = lesson["snapshot"]
    replay, live = lesson["updates"][:2]
    client = DashboardV1Client(source_label="Учебные данные · REST / WebSocket (тестовый драйвер)")
    _, window = dashboard
    artifacts = os.environ.get("OPERATOR_INTEGRATION_ARTIFACTS")
    output = Path(artifacts) if artifacts else None
    artifact_name = "dashboard-project-network" if backend_checkout else "dashboard-network"
    with local_backend(initial, backend_checkout) as backend:
        assert render_rows(dashboard, client.view(PLAYBACK_NOW)) == []
        assert window.status.text() == "Загрузка данных"
        snapshot = synchronize(backend, client)
        assert snapshot == initial
        assert_view_records(client.view(PLAYBACK_NOW), initial["vehicles"])
        snapshot_rows = render_rows(dashboard, client.view(PLAYBACK_NOW))
        assert snapshot_rows == [
            ["БПЛА", "Данные актуальны", "18.5 / 50", "90", "1.25", "85", "90"],
            ["НРТК", "Данные актуальны", "0 / -3", "0", "0", "76", "0"],
            ["БЭК", "Нет данных", "—", "—", "—", "—", "—"],
        ]
        subscription = client.cursor.subscription_path
        assert subscription == "/api/v1/telemetry/live?stream_id=lesson+%2F+A&after=12"

        # Publish one event between GET and WS, and another after the WS handshake.
        backend.command("publish", replay)
        with backend.subscribe(client.cursor) as websocket:
            replayed_frame = receive_event(websocket, client, replay)
            assert client.cursor == StreamCursor(initial["stream_id"], 13)
            backend.command("publish", live)
            live_frame = receive_event(websocket, client, live)
            assert client.cursor == StreamCursor(initial["stream_id"], 14)

        expected = [replay["vehicle"], initial["vehicles"][1], live["vehicle"]]
        view = client.view(PLAYBACK_NOW)
        assert_view_records(view, expected)
        assert view.connection is DashboardConnection.CONNECTED
        assert window.table.columnCount() == 7
        headers = [window.table.horizontalHeaderItem(i).text() for i in range(7)]
        assert headers[2:] == ["X / Y, м", "Курс, °", "Скорость, м/с", "Заряд, %", "Связь, %"]
        live_rows = render_rows(dashboard, view)
        assert live_rows == [
            ["БПЛА", "Данные актуальны", "20.25 / 50", "—", "0", "80", "—"],
            snapshot_rows[1],
            ["БЭК", "Данные актуальны", "8 / 11", "15", "0.8", "92", "86"],
        ]
        assert window.status.text() == "Данные актуальны"

        status, _, body = backend.read_snapshot()
        assert status == 200
        assert json.loads(body) == initial | {"sequence": 14, "vehicles": expected}
        if output is not None:
            output.mkdir(parents=True, exist_ok=True)
            assert window.grab().save(str(output / f"{artifact_name}.png"))
    assert backend.exit_code == 0
    if output is not None:
        evidence = {
            "backend": "project" if backend_checkout else "reference",
            "endpoint": f"127.0.0.1:{backend.port}",
            "rest_status": 200,
            "snapshot": snapshot,
            "subscription": subscription,
            "replayed_frame": replayed_frame,
            "live_frame": live_frame,
            "qt_headers": headers,
            "qt_initial_rows": snapshot_rows,
            "qt_live_rows": live_rows,
            "backend_exit_code": backend.exit_code,
        }
        (output / f"{artifact_name}.json").write_text(
            json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
        )


def test_empty_snapshot_over_rest_and_websocket(lesson, dashboard, backend_checkout):
    initial = lesson["snapshot"] | {"sequence": 0, "vehicles": []}
    client = DashboardV1Client()
    with local_backend(initial, backend_checkout) as backend:
        assert synchronize(backend, client) == initial
        with backend.subscribe(client.cursor):
            view = client.view(PLAYBACK_NOW)
            assert view.connection is DashboardConnection.CONNECTED
            assert view.status is DashboardStatus.EMPTY
            assert render_rows(dashboard, view) == []
            assert dashboard[1].status.text() == "Нет данных"


def test_duplicate_frames_keep_the_first_observation(lesson):
    first, second = lesson["updates"][:2]
    conflicting_copy = first | {"vehicle": first["vehicle"] | {"battery_pct": 1}}
    client = DashboardV1Client()
    with local_backend(lesson["snapshot"]) as backend:
        synchronize(backend, client)
        with backend.subscribe(client.cursor) as websocket:
            backend.command("publish", first)
            receive_event(websocket, client, first)
            accepted = client.view(PLAYBACK_NOW)
            for duplicate in (first, conflicting_copy):
                backend.command("send", duplicate)
                receive_event(websocket, client, duplicate, UpdateResult.IGNORED)
                assert client.cursor.sequence == 13
                assert client.view(PLAYBACK_NOW) == accepted
            backend.command("publish", second)
            receive_event(websocket, client, second)
            assert client.cursor.sequence == 14


def test_gap_requires_another_snapshot_before_live_updates(lesson):
    missed, after_gap, next_event = lesson["updates"][:3]
    client = DashboardV1Client()
    with local_backend(lesson["snapshot"]) as backend:
        synchronize(backend, client)
        with backend.subscribe(client.cursor) as websocket:
            backend.command("publish", missed, deliver=False)
            backend.command("publish", after_gap)
            receive_event(websocket, client, after_gap, UpdateResult.RESYNC)
            assert client.cursor is None
            stale = client.view(PLAYBACK_NOW)
            assert stale.connection is DashboardConnection.DISCONNECTED
            assert stale.platforms[0].status is DashboardStatus.STALE
            assert stale.platforms[0].reading.position == Point(18.5, 50)
            assert stale.platforms[2].status is DashboardStatus.EMPTY

        restored = synchronize(backend, client)
        assert restored["sequence"] == 14
        assert restored["vehicles"][0] == missed["vehicle"]
        assert restored["vehicles"][2] == after_gap["vehicle"]
        assert_view_records(client.view(PLAYBACK_NOW), restored["vehicles"])
        with backend.subscribe(client.cursor) as websocket:
            backend.command("publish", next_event)
            receive_event(websocket, client, next_event)
            assert client.cursor.sequence == 15


def test_expired_cursor_is_rejected_explicitly(lesson, backend_checkout):
    initial = lesson["snapshot"]
    client = DashboardV1Client()
    with local_backend(initial, backend_checkout) as backend:
        synchronize(backend, client)
        for event in lesson["updates"][:3]:
            backend.command("publish", event)
        with backend.subscribe(client.cursor) as websocket:
            receive_event(websocket, client, {
                "schema_version": 1, "type": "resync_required",
                "stream_id": initial["stream_id"], "reason": "cursor_unavailable",
            }, UpdateResult.RESYNC)
            with pytest.raises(ConnectionClosedOK):
                websocket.recv(timeout=TIMEOUT)
        assert client.cursor is None
        assert synchronize(backend, client)["sequence"] == 15
        with backend.subscribe(client.cursor) as websocket:
            latest = lesson["updates"][3]
            backend.command("publish", latest)
            receive_event(websocket, client, latest)


def test_session_change_invalidates_and_replaces_the_snapshot(lesson, backend_checkout):
    initial = lesson["snapshot"]
    replacement = initial | {"stream_id": "lesson / B", "sequence": 0, "vehicles": initial["vehicles"][:2]}
    client = DashboardV1Client()
    with local_backend(initial, backend_checkout) as backend:
        synchronize(backend, client)
        with backend.subscribe(client.cursor) as websocket:
            new_stream = backend.command("change_session", replacement)
            assert isinstance(new_stream, str) and new_stream and new_stream != initial["stream_id"]
            receive_event(websocket, client, {
                "schema_version": 1, "type": "resync_required",
                "stream_id": new_stream, "reason": "cursor_unavailable",
            }, UpdateResult.RESYNC)
            with pytest.raises(ConnectionClosedOK):
                websocket.recv(timeout=TIMEOUT)
        assert client.cursor is None
        assert client.view(PLAYBACK_NOW).platforms[0].status is DashboardStatus.STALE
        assert synchronize(backend, client) == replacement | {"stream_id": new_stream}
        assert_view_records(client.view(PLAYBACK_NOW), replacement["vehicles"])
        new_event = lesson["updates"][0] | {"stream_id": new_stream, "sequence": 1}
        with backend.subscribe(client.cursor) as websocket:
            backend.command("publish", new_event)
            receive_event(websocket, client, new_event)
            assert client.cursor == StreamCursor(new_stream, 1)


def test_disconnect_reconnect_and_backend_restart(lesson, dashboard, backend_checkout):
    initial = lesson["snapshot"]
    first, missed, third, _ = lesson["updates"]
    client = DashboardV1Client()
    with local_backend(initial, backend_checkout) as backend:
        synchronize(backend, client)
        with backend.subscribe(client.cursor) as websocket:
            backend.command("publish", first)
            receive_event(websocket, client, first)
            websocket.close(code=1000)
            with pytest.raises(ConnectionClosedOK):
                websocket.recv(timeout=TIMEOUT)
            client.connection_lost("Связь с тестовым сервером потеряна")
            disconnected = client.view(PLAYBACK_NOW)
            assert disconnected.connection is DashboardConnection.DISCONNECTED
            assert render_rows(dashboard, disconnected)[0][1:3] == ["Данные устарели", "20.25 / 50"]
            assert dashboard[1].status.text() == "Связь с тестовым сервером потеряна"
            assert client.cursor is None
        backend.command("publish", missed)
        assert synchronize(backend, client)["sequence"] == 14
        with backend.subscribe(client.cursor) as websocket:
            backend.command("publish", third)
            receive_event(websocket, client, third)
            backend.crash()
            with pytest.raises(ConnectionClosedError) as closed:
                websocket.recv(timeout=TIMEOUT)
            assert closed.value.rcvd is None
            with pytest.raises(ConnectionError):
                backend.read_snapshot()
            client.connection_lost("Тестовый сервер недоступен")
            assert client.cursor is None
            assert client.view(PLAYBACK_NOW).platforms[0].status is DashboardStatus.STALE
    assert backend.exit_code != 0

    replacement = initial | {"stream_id": "lesson / restarted", "sequence": 0}
    current = first | {"stream_id": replacement["stream_id"], "sequence": 1}
    with local_backend(replacement, backend_checkout) as restarted:
        assert synchronize(restarted, client) == replacement
        with restarted.subscribe(client.cursor) as websocket:
            restarted.command("publish", current)
            receive_event(websocket, client, current)
    assert restarted.exit_code == 0
    assert client.cursor == StreamCursor(replacement["stream_id"], 1)
    assert client.view(PLAYBACK_NOW).platforms[0].status is DashboardStatus.READY


def test_backend_process_exits_even_if_the_test_body_raises(lesson, backend_checkout):
    with pytest.raises(RuntimeError, match="deliberate test interruption"):
        with local_backend(lesson["snapshot"], backend_checkout) as backend:
            assert backend.read_snapshot()[0] == 200
            raise RuntimeError("deliberate test interruption")
    assert backend.exit_code == 0


def test_standalone_dashboard_without_backend():
    result = subprocess.run(
        [sys.executable, "main.py", "--dashboard-fixture", "--smoke-test"],
        cwd=ROOT, timeout=30, check=True, capture_output=True, text=True, encoding="utf-8",
    )
    assert "Dashboard v1 fixture smoke passed" in result.stdout


def test_simulation_source_through_versioned_rest_websocket_and_desktop():
    examples = ROOT / "contracts/dashboard/v2/examples/valid"
    initial = json.loads((examples / "snapshot.json").read_bytes())
    update = json.loads((examples / "vehicle_update.json").read_bytes())
    client = DashboardV2Client()
    with local_backend(initial, ROOT) as backend:
        status, _, snapshot = backend.read_snapshot("/api/v2/vehicles")
        assert status == 200 and json.loads(snapshot) == initial
        legacy_status, _, legacy_snapshot = backend.read_snapshot()
        assert legacy_status == 200
        legacy_client = DashboardV1Client()
        assert legacy_client.accept_snapshot(legacy_snapshot)
        assert not legacy_client.accept_snapshot(snapshot)

        # Publish between GET and subscription to exercise v2 replay.
        backend.command("publish", update)
        assert client.accept_snapshot(snapshot)
        with backend.subscribe(client.cursor) as websocket:
            receive_event(websocket, client, update)
            next_update = dict(update, sequence=14, vehicle=dict(update["vehicle"], speed_mps=2))
            backend.command("publish", next_update)
            receive_event(websocket, client, next_update)
            assert client.cursor.sequence == 14
            now = datetime.fromisoformat(next_update["vehicle"]["observed_at"])
            card, = client.view(now).platforms
            assert card.platform.source == "simulation"
            assert card.reading.speed_mps == 2
            assert card.reading.battery_percent == 0

            next_stream = backend.command("change_session", initial)
            receive_event(websocket, client, {
                "schema_version": 2, "type": "resync_required", "stream_id": next_stream,
                "reason": "cursor_unavailable",
            }, UpdateResult.RESYNC)
            assert client.cursor is None
            assert client.view(now).platforms[0].status == DashboardStatus.STALE
        status, _, snapshot = backend.read_snapshot("/api/v2/vehicles")
        assert status == 200 and client.accept_snapshot(snapshot)
        assert client.cursor == StreamCursor(next_stream, 0, schema_version=2)
        assert backend.read_snapshot()[2] == legacy_snapshot
