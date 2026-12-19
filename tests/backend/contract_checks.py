"""Отдельный прогон с JSON Schema и примерами из #1, см. backend/README.md."""

import json
from pathlib import Path

import httpx
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError
import pytest
from referencing import Registry, Resource

from backend.main import create_app
from backend.vehicles.memory import InMemoryVehicleRepository
from backend.vehicles.models import Vehicle, VehiclesSnapshot
from contracts.training_v1_adapters import (
    from_dashboard_vehicle, from_route_v1, from_sensor_recording, from_session_v1,
)
from operator_stub.dashboard_v1 import DashboardV1Client, StreamCursor
from operator_stub.sensor_data import load_recording
from operator_stub.service import OperatorService


CHECKOUT = Path(__file__).resolve().parents[2]
CONTRACTS = CHECKOUT / "contracts"
ROOT = CONTRACTS / "dashboard/v1"


def load(name):
    return json.loads((ROOT / name).read_bytes())


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="module")
def schema():
    vehicle = load("vehicle.schema.json")
    registry = Registry().with_resource(vehicle["$id"], Resource.from_contents(vehicle))
    return Draft202012Validator(
        load("snapshot.schema.json"), registry=registry, format_checker=FormatChecker(["date-time"]),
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


@pytest.fixture(scope="module")
def training_schema():
    document = json.loads((CONTRACTS / "training-v1.schema.json").read_bytes())
    Draft202012Validator.check_schema(document)
    return Draft202012Validator(document, format_checker=FormatChecker(["date-time"]))


TRAINING_CASES = json.loads((CONTRACTS / "training-v1.fixtures.json").read_bytes())


@pytest.mark.parametrize("case", TRAINING_CASES, ids=lambda case: case["name"])
def test_training_v1_fixtures(training_schema, case):
    assert training_schema.is_valid(case["document"]) is case["valid"]


@pytest.mark.parametrize("change", [
    {"schema_version": True}, {"schema_version": "1"}, {"type": "unknown"},
    {"heading_deg": 360}, {"speed_mps": -1}, {"position": {"x_m": float("inf"), "y_m": 0}},
    {"battery_pct": 101}, {"link_pct": False}, {"elapsed_s": -0.001},
    {"observed_at": "2026-12-12T23:59:60Z"}, {"observed_at": "2026-12-12T00:00:00Z\n"},
])
def test_training_v1_rejects_bad_telemetry(training_schema, change):
    first = TRAINING_CASES[0]["document"]
    assert not training_schema.is_valid(first | change)


def test_training_v1_validates_adapted_legacy_data(training_schema):
    context = {"scene_id": "classroom", "dataset_id": "lesson"}
    vehicles = load("examples/valid/snapshot.json")["vehicles"]
    for vehicle in vehicles:
        training_schema.validate(from_dashboard_vehicle(vehicle, **context))
    for path in sorted((CHECKOUT / "examples").glob("*.txt")):
        for document in from_sensor_recording(load_recording(path), **context, platform_id="demo-ugv", label="Demo"):
            training_schema.validate(document)
    service = OperatorService()
    service.connect("demo-ugv")
    for document in from_session_v1(service.export_snapshot(), **context):
        training_schema.validate(document)
    route = {"format": "operator-stub-route", "version": 1, "coordinate_system": "demo-local",
             "points": [{"x": 10, "y": 3}]}
    training_schema.validate(from_route_v1(route, **context, mission_id="lesson-route"))
