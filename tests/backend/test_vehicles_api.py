"""Проверки реального ASGI-приложения без сетевого сервера и Qt."""

import asyncio
from datetime import datetime, timezone
import json
from threading import Event

import httpx
import pytest

from backend.main import create_app
from backend.vehicles.fixtures import demo_snapshot
from backend.vehicles.memory import InMemoryVehicleRepository
from backend.vehicles.models import Vehicle, VehiclesSnapshot
from operator_stub.dashboard_data import DashboardStatus
from operator_stub.dashboard_v1 import DashboardV1Client, StreamCursor


PATH = "/api/v1/vehicles"
pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


def client_for(repository=None, *, raise_app_exceptions=True):
    transport = httpx.ASGITransport(app=create_app(repository), raise_app_exceptions=raise_app_exceptions)
    return httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1")


async def test_default_snapshot_can_be_consumed_by_desktop():
    async with client_for() as client:
        response = await client.get(PATH)
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/json"
        assert response.headers["cache-control"] == "no-store"
        data = response.json()
        assert (await client.get(PATH)).json() == data

    assert set(data) == {"schema_version", "stream_id", "sequence", "vehicles"}
    assert data["schema_version"] == 1
    assert data["sequence"] == 0
    first, second, third = data["vehicles"]
    assert [first["id"], second["id"], third["id"]] == ["fixture-uav", "fixture-ugv", "fixture-usv"]
    assert second["speed_mps"] == 0
    for key in ("observed_at", "position", "heading_deg", "speed_mps", "battery_pct", "link_pct"):
        assert third[key] is None

    dashboard = DashboardV1Client()
    assert dashboard.accept_snapshot(response.content)
    assert dashboard.cursor == StreamCursor(data["stream_id"], 0)
    cards = dashboard.view(datetime(2026, 12, 12, 12, 0, 2, tzinfo=timezone.utc)).platforms
    assert [item.status for item in cards] == [
        DashboardStatus.READY, DashboardStatus.READY, DashboardStatus.EMPTY,
    ]
    assert cards[1].reading.speed_mps == 0


async def test_new_app_starts_an_independent_session():
    async with client_for() as left, client_for() as right:
        first = (await left.get(PATH)).json()
        second = (await right.get(PATH)).json()
        assert first["stream_id"] != second["stream_id"]


async def test_empty_injected_snapshot():
    snapshot = VehiclesSnapshot(schema_version=1, stream_id="empty", sequence=0, vehicles=())
    async with client_for(InMemoryVehicleRepository(snapshot)) as client:
        response = await client.get(PATH)
    assert response.status_code == 200
    assert response.json() == {"schema_version": 1, "stream_id": "empty", "sequence": 0, "vehicles": []}
    dashboard = DashboardV1Client()
    assert dashboard.accept_snapshot(response.content)
    assert dashboard.cursor == StreamCursor("empty", 0)


async def test_local_recording_reaches_dashboard_without_losing_zeros_or_missing_values(tmp_path):
    record = {
        "id": "recording-01", "label": "Учебная запись", "source": "recording",
        "observed_at": "2026-12-12T12:00:01.250Z", "position": None,
        "heading_deg": 0, "speed_mps": 0, "battery_pct": 0, "link_pct": None,
    }
    data = {"schema_version": 1, "stream_id": "lesson 1/a", "sequence": 12, "vehicles": [record]}
    path = tmp_path / "snapshot.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    store = InMemoryVehicleRepository(VehiclesSnapshot.model_validate_json(path.read_bytes()))
    async with client_for(store) as client:
        response = await client.get(PATH)
    assert response.status_code == 200
    assert response.json() == data
    dashboard = DashboardV1Client()
    assert dashboard.accept_snapshot(response.content)
    assert dashboard.cursor == StreamCursor("lesson 1/a", 12)
    card, = dashboard.view(datetime(2026, 12, 12, 12, 0, 2, tzinfo=timezone.utc)).platforms
    assert card.platform.source == "recording"
    assert card.reading.battery_percent == 0
    assert card.reading.link_quality_percent is None
    assert card.reading.position is None


@pytest.mark.parametrize(("method", "path", "status", "detail"), [
    ("GET", PATH + "/unknown", 404, "Not Found"),
    ("GET", "/api/v2/vehicles", 404, "Not Found"),
    ("POST", PATH, 405, "Method Not Allowed"),
    ("PUT", PATH, 405, "Method Not Allowed"),
    ("PATCH", PATH, 405, "Method Not Allowed"),
    ("DELETE", PATH, 405, "Method Not Allowed"),
    ("GET", PATH + "?after=12", 422, "Некорректные параметры запроса"),
    ("GET", PATH + "?stream_id=private-value", 422, "Некорректные параметры запроса"),
])
async def test_read_only_request_errors(method, path, status, detail):
    async with client_for() as client:
        before = (await client.get(PATH)).json()
        response = await client.request(method, path)
        assert response.status_code == status
        assert response.headers["content-type"] == "application/json"
        assert response.json() == {"detail": detail}
        if status == 405:
            assert response.headers["allow"] == "GET"
        assert (await client.get(PATH)).json() == before


@pytest.mark.parametrize("label", [None, "\ud800"])
async def test_invalid_source_snapshot_is_rejected_before_serialization(label):
    class BrokenRepository:
        def snapshot(self):
            # Simulate a provider bypassing Pydantic's constructor.
            initial = demo_snapshot()
            record = initial.vehicles[0].model_copy(update={"label": label})
            return initial.model_copy(update={"vehicles": (record,)})

    async with client_for(BrokenRepository()) as client:
        response = await client.get(PATH)
    assert response.status_code == 500
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"detail": "Некорректный снимок источника"}


@pytest.mark.parametrize(("failure", "status", "detail"), [
    (OSError("private-source-path"), 503, "Учебный источник недоступен"),
    (RuntimeError("private diagnostic"), 500, "Внутренняя ошибка сервера"),
])
async def test_repository_failure_has_public_json_response(failure, status, detail):
    class BrokenRepository:
        def snapshot(self):
            raise failure

    # ASGI servers send the fallback response and log the original exception.
    async with client_for(BrokenRepository(), raise_app_exceptions=False) as client:
        response = await client.get(PATH)
    assert response.status_code == status
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"detail": detail}


async def test_openapi_declares_the_snapshot_and_errors():
    async with client_for() as client:
        spec = (await client.get("/openapi.json")).json()
        assert (await client.get("/docs")).status_code == 200
    assert list(spec["paths"]) == [PATH, "/api/v1/recordings", "/api/v1/recordings/{recording_id}"]
    assert list(spec["paths"][PATH]) == ["get"]
    operation = spec["paths"][PATH]["get"]
    assert not operation.get("parameters")
    assert "requestBody" not in operation
    responses = operation["responses"]
    assert set(responses) == {"200", "422", "500", "503"}
    assert responses["200"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/VehiclesSnapshot",
    }
    assert responses["200"]["headers"]["Cache-Control"]["schema"]["const"] == "no-store"
    for status in ("422", "500", "503"):
        assert responses[status]["content"]["application/json"]["schema"] == {
            "$ref": "#/components/schemas/ApiError",
        }
    schemas = spec["components"]["schemas"]
    envelope = schemas["VehiclesSnapshot"]
    assert set(envelope["required"]) == {"schema_version", "stream_id", "sequence", "vehicles"}
    assert envelope["properties"]["schema_version"]["const"] == 1
    assert envelope["properties"]["sequence"]["minimum"] == 0
    assert "position" in schemas["Vehicle"]["required"]


async def test_update_between_read_and_serialization_preserves_both_cursors():
    initial = demo_snapshot()
    store = InMemoryVehicleRepository(initial)
    captured, resume = Event(), Event()

    class PausedReader:
        def snapshot(self):
            result = store.snapshot()
            captured.set()
            assert resume.wait(timeout=5)
            return result

    async with client_for(PausedReader()) as client:
        pending = asyncio.create_task(client.get(PATH))
        try:
            assert await asyncio.to_thread(captured.wait, 5)
            record = initial.vehicles[0].model_dump()
            updated = store.replace(Vehicle.model_validate({**record, "speed_mps": 7, "position": None}))
        finally:
            resume.set()
        before = await pending
        after = await client.get(PATH)

    assert before.json() == initial.model_dump(mode="json")
    assert after.json() == updated.model_dump(mode="json")
    assert before.json()["vehicles"][0]["speed_mps"] == 1.2
    assert after.json()["vehicles"][0]["speed_mps"] == 7
    assert after.json()["vehicles"][0]["position"] is None
    assert updated.vehicles[1:] == initial.vehicles[1:]
    assert updated.stream_id == initial.stream_id
    assert updated.sequence == initial.sequence + 1
    dashboard = DashboardV1Client()
    assert dashboard.accept_snapshot(after.content)
    assert dashboard.cursor == StreamCursor(initial.stream_id, 1)
