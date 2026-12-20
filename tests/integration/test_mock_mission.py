"""Fixed sources through the actual ASGI routes and offline playback. No TCP listener."""

from contextlib import ExitStack
from datetime import datetime, timezone
import json
from pathlib import Path

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from adapters import MockUAV, MockUGV, MockUSV
from backend.main import create_app
from backend.vehicles.memory import InMemoryVehicleRepository
from backend.vehicles.models import Vehicle, VehiclesSnapshot
from contracts.training_v1_adapters import from_dashboard_vehicle, from_route_v1
from operator_stub.dashboard_v1 import DashboardV1Client, UpdateResult
from operator_stub.models import Point
from operator_stub.recorded_mission import MissionDraft
from operator_stub.recorded_playback import PlaybackEvent as Event, PlaybackStatus as Status


CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"


@pytest.fixture(scope="module")
def schemas():
    pytest.importorskip('jsonschema')
    from jsonschema import Draft202012Validator, FormatChecker
    from referencing import Registry, Resource

    files = ("dashboard/v1/vehicle", "dashboard/v1/snapshot", "dashboard/v1/vehicle_update", "training-v1")
    documents = [json.loads((CONTRACTS / f"{name}.schema.json").read_bytes()) for name in files]
    registry = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in documents)
    return {
        name: Draft202012Validator(schema, registry=registry, format_checker=FormatChecker(["date-time"]))
        for name, schema in zip(files, documents, strict=True)
    }


@pytest.fixture(scope="module", params=[MockUAV, MockUGV, MockUSV])
def exchange(request):
    source = request.param()
    original = json.loads(source.read_recording())
    store = InMemoryVehicleRepository(VehiclesSnapshot.model_validate(original["snapshot"]))
    dashboard = DashboardV1Client()
    with TestClient(create_app(store)) as http:
        response = http.get("/api/v1/vehicles")
        assert response.status_code == 200
        snapshot = response.json()
        assert snapshot == original["snapshot"]
        assert dashboard.accept_snapshot(response.content)
        # Publish known fixture observations only inside this test's in-memory repository.
        for update in original["updates"]:
            store.replace(Vehicle.model_validate(update["vehicle"]))
        updates = []
        with http.websocket_connect(dashboard.cursor.subscription_path) as socket:
            for expected in original["updates"]:
                frame = socket.receive_json()
                assert frame == expected
                assert dashboard.receive(json.dumps(frame)) == UpdateResult.APPLIED
                updates.append(frame)
        assert http.get("/api/v1/vehicles").json()["vehicles"] == [updates[-1]["vehicle"]]

    return source, snapshot, updates, dashboard.cursor


def test_mock_through_read_only_dashboard_and_recorded_mission(exchange):
    source, snapshot, updates, cursor = exchange
    context = {"dataset_id": snapshot["stream_id"], "scene_id": "lesson"}
    draft = MissionDraft(source.platform_id, (Point(2, 3), Point(4, 5)))
    session = draft.prepare({"snapshot": snapshot, "updates": updates}).transition(Event.START)
    assert session.vehicle == snapshot["vehicles"][0]
    for update in updates:
        session = session.transition(Event.RECORD, sequence=update["sequence"])
        assert session.vehicle == update["vehicle"]
    assert session.state.sequence == cursor.sequence
    assert session.state.status == Status.RUNNING
    completed = session.transition(Event.FINISH)
    assert completed.state.status == Status.COMPLETED
    plan = from_route_v1(completed.route.to_route_v1(), mission_id="example-route", **context)
    assert plan["platform_id"] == source.platform_id
    assert plan["status"] is None and plan["waypoint_index"] is None


def test_schemas_cover_all_messages_and_static_plan(exchange, schemas):
    source, snapshot, updates, _ = exchange
    schemas["dashboard/v1/snapshot"].validate(snapshot)
    for update in updates:
        schemas["dashboard/v1/vehicle_update"].validate(update)
    context = {"dataset_id": snapshot["stream_id"], "scene_id": "lesson"}
    for vehicle in snapshot["vehicles"] + [u["vehicle"] for u in updates]:
        schemas["training-v1"].validate(from_dashboard_vehicle(vehicle, **context))
    draft = MissionDraft(source.platform_id, (Point(2, 3), Point(4, 5)))
    schemas["training-v1"].validate(from_route_v1(draft.to_route_v1(), mission_id="example-route", **context))


def test_dashboard_displays_every_recorded_value(exchange, monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    from operator_stub.dashboard_fixture import DashboardFixtureWindow

    source, snapshot, updates, _ = exchange
    app = widgets.QApplication.instance() or widgets.QApplication([])
    window = DashboardFixtureWindow(live=True)
    client = DashboardV1Client(source_label=f"Учебная запись · {source.platform_id}")
    try:
        window.show()
        for message in (snapshot, *updates):
            if message is snapshot:
                assert client.accept_snapshot(json.dumps(message))
                vehicle = message["vehicles"][0]
            else:
                assert client.receive(json.dumps(message)) == UpdateResult.APPLIED
                vehicle = message["vehicle"]
            timestamp = vehicle["observed_at"]
            now = datetime.fromisoformat(timestamp) if timestamp else datetime(2026, 12, 12, tzinfo=timezone.utc)
            window.view_changed.emit(client.view(now))
            app.processEvents()
            table = window.table
            assert table.rowCount() == 1
            row = [table.item(0, column).text() for column in range(table.columnCount())]
            position = vehicle["position"]
            assert row[0] == vehicle["label"]
            assert row[1] == ("Данные актуальны" if timestamp else "Нет данных")
            assert row[2] == (f"{position['x_m']:g} / {position['y_m']:g}" if position else "—")
            for column, key in enumerate(("heading_deg", "speed_mps", "battery_pct", "link_pct"), start=3):
                value = vehicle[key]
                assert row[column] == ("—" if value is None else f"{value:g}")
            image = tmp_path / f"{source.platform_id}-{message['sequence']}.png"
            assert window.grab().save(str(image))
    finally:
        window.close()
        app.processEvents()


def test_three_open_streams_continue_independently_after_one_repository_error():
    class InterruptedRepository(InMemoryVehicleRepository):
        async def next_message(self, stream_id, after):
            if after == 1:  # Fail only the UAV's second read.
                raise OSError("Fixture unavailable")
            return await super().next_message(stream_id, after)

    with ExitStack() as stack:
        streams = {}
        for source in (MockUAV(), MockUGV(), MockUSV()):
            lesson = json.loads(source.read_recording())
            repository = InterruptedRepository if isinstance(source, MockUAV) else InMemoryVehicleRepository
            store = repository(VehiclesSnapshot.model_validate(lesson["snapshot"]))
            http = stack.enter_context(TestClient(create_app(store)))
            dashboard = DashboardV1Client()
            assert dashboard.accept_snapshot(http.get("/api/v1/vehicles").content)
            socket = stack.enter_context(http.websocket_connect(dashboard.cursor.subscription_path))
            session = MissionDraft(source.platform_id, (Point(1, 2),)).prepare(lesson).transition(Event.START)
            streams[source.platform_id] = store, dashboard, socket, session, lesson["updates"]

        # All three subscriptions are open before publishing any observations.
        for platform_id, (store, dashboard, socket, session, updates) in streams.items():
            for expected in updates:
                store.replace(Vehicle.model_validate(expected["vehicle"]))
                if platform_id == "lesson-uav" and expected["sequence"] == 2:
                    with pytest.raises(WebSocketDisconnect) as error:
                        socket.receive_json()
                    assert error.value.code == 1013
                    dashboard.connection_lost("Учебный источник недоступен")
                    failed = session.transition(Event.FAIL)
                    assert failed.state.status == Status.FAILED
                    assert failed.state.sequence == 1
                    assert failed.vehicle == updates[0]["vehicle"]
                    break
                frame = socket.receive_json()
                assert frame == expected
                assert dashboard.receive(json.dumps(frame)) == UpdateResult.APPLIED
                session = session.transition(Event.RECORD, sequence=frame["sequence"])
            else:
                assert platform_id in ("lesson-ugv", "lesson-usv")
                assert session.state.sequence == dashboard.cursor.sequence == updates[-1]["sequence"]
                assert session.vehicle == updates[-1]["vehicle"]
                assert session.transition(Event.FINISH).state.status == Status.COMPLETED
