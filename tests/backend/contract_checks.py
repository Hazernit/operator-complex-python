"""Отдельный прогон с JSON Schema и примерами из #1, см. backend/README.md."""

import json
from pathlib import Path

import httpx
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError
import pytest
from referencing import Registry, Resource
from starlette.testclient import TestClient

from backend.main import create_app
from backend.vehicles.memory import InMemoryVehicleRepository
from backend.vehicles.models import Vehicle, VehiclesSnapshot, VehicleUpdate
from operator_stub.dashboard_v1 import DashboardV1Client, StreamCursor


ROOT = Path(__file__).resolve().parents[2] / "contracts/dashboard/v1"


def load(name):
    return json.loads((ROOT / name).read_bytes())


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="module")
def vehicle_schema_registry():
    vehicle = load("vehicle.schema.json")
    return Registry().with_resource(vehicle["$id"], Resource.from_contents(vehicle))


@pytest.fixture(scope="module")
def schema(vehicle_schema_registry):
    return Draft202012Validator(
        load("snapshot.schema.json"), registry=vehicle_schema_registry, format_checker=FormatChecker(["date-time"]),
    )


@pytest.mark.anyio
@pytest.mark.parametrize("name", ["snapshot", "snapshot-empty"])
async def test_shared_examples_through_http_and_desktop(schema, name):
    expected = load(f"examples/valid/{name}.json")
    store = InMemoryVehicleRepository(VehiclesSnapshot.model_validate(expected))
    transport = httpx.ASGITransport(app=create_app(store))
    dashboard = DashboardV1Client()
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
        response = await client.get("/api/v1/vehicles")
        assert response.status_code == 200
        schema.validate(response.json())
        assert response.json() == expected
        assert dashboard.accept_snapshot(response.content)
        assert dashboard.cursor == StreamCursor(expected["stream_id"], expected["sequence"])
        if name == "snapshot":
            update = load("examples/valid/vehicle_update.json")
            store.replace(Vehicle.model_validate(update["vehicle"]))
            current = (await client.get("/api/v1/vehicles")).json()
            schema.validate(current)
            assert current["stream_id"] == update["stream_id"]
            assert current["sequence"] == update["sequence"]
            assert current["vehicles"][0] == update["vehicle"]


@pytest.mark.anyio
async def test_default_session_matches_shared_vehicle_records(schema):
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
        data = (await client.get("/api/v1/vehicles")).json()
    schema.validate(data)
    assert data["vehicles"] == load("examples/valid/snapshot.json")["vehicles"]


def test_shared_invalid_records_and_duplicate_ids_are_rejected():
    for path in sorted((ROOT / "examples/invalid").glob("*.json")):
        kind = path.stem.split("-")[0]
        if kind in ("vehicle", "snapshot"):
            model = Vehicle if kind == "vehicle" else VehiclesSnapshot
            with pytest.raises(ValidationError):
                model.model_validate_json(path.read_bytes())
    with pytest.raises(ValidationError, match="id"):
        VehiclesSnapshot.model_validate(load("examples/semantic/snapshot-duplicate-id.json"))


@pytest.mark.parametrize("kind,after", (("vehicle_update", 12), ("resync_required", 14)))
def test_actual_websocket_frame_matches_shared_schema(vehicle_schema_registry, kind, after):
    initial = VehiclesSnapshot.model_validate(load("examples/valid/snapshot.json"))
    update = VehicleUpdate.model_validate(load("examples/valid/vehicle_update.json"))
    repository = InMemoryVehicleRepository(initial)
    repository.replace(update.vehicle)
    with TestClient(create_app(repository)) as http:
        with http.websocket_connect(f"/api/v1/telemetry/live?stream_id={initial.stream_id}&after={after}") as socket:
            frame = socket.receive_json()
    assert frame["type"] == kind
    validator = Draft202012Validator(
        load(f"{kind}.schema.json"), registry=vehicle_schema_registry, format_checker=FormatChecker(["date-time"]),
    )
    validator.validate(frame)
