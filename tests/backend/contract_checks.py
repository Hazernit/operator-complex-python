"""Отдельный прогон с JSON Schema и примерами из #1, см. backend/README.md."""

from datetime import datetime
import hashlib
import json
from pathlib import Path

import httpx
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError
import pytest
from referencing import Registry, Resource
from starlette.testclient import TestClient

from backend.main import create_app
from backend.vehicles.memory import InMemoryVehicleRepository, InMemoryVehicleRepositoryV2
from backend.vehicles.models import (
    ResyncRequiredV2, Vehicle, VehicleV2, VehiclesSnapshot, VehiclesSnapshotV2, VehicleUpdate, VehicleUpdateV2,
)
from contracts.training_v1_adapters import (
    from_dashboard_vehicle, from_route_v1, from_sensor_recording, from_session_v1, to_dashboard_vehicle,
)
from contracts.training_v1_validation import main as training_intake_main, read_dataset, read_document
from operator_stub.models import Point
from operator_stub.recorded_mission import MissionDraft
from operator_stub.recorded_playback import PlaybackEvent, PlaybackStatus
from operator_stub.sensor_data import load_recording
from operator_stub.service import OperatorService
from operator_stub.dashboard_v1 import DashboardV1Client, StreamCursor
from operator_stub.dashboard_v2 import DashboardV2Client, UpdateResult
from test_telemetry_live import backend_http, connect


CHECKOUT = Path(__file__).resolve().parents[2]
CONTRACTS = CHECKOUT / "contracts"
ROOT = CONTRACTS / "dashboard/v1"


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


V2 = ROOT.with_name("v2")
V2_MODELS = {
    "vehicle": VehicleV2, "snapshot": VehiclesSnapshotV2, "vehicle_update": VehicleUpdateV2,
    "resync_required": ResyncRequiredV2,
}


@pytest.fixture(scope="module")
def v2_schemas():
    documents = {
        kind: json.loads((V2 / f"{kind}.schema.json").read_bytes()) for kind in V2_MODELS
    }
    registry = Registry().with_resources(
        (schema["$id"], Resource.from_contents(schema)) for schema in documents.values()
    )
    for schema in documents.values():
        Draft202012Validator.check_schema(schema)
    return {
        kind: Draft202012Validator(schema, registry=registry, format_checker=FormatChecker(["date-time"]))
        for kind, schema in documents.items()
    }


@pytest.mark.parametrize("path", sorted(V2.glob("examples/*/*.json")), ids=lambda path: path.stem)
def test_v2_examples_agree_with_backend_models(v2_schemas, path):
    kind = path.stem.split("-")[0]
    raw = path.read_bytes()
    if path.parent.name == "valid":
        v2_schemas[kind].validate(json.loads(raw))
        V2_MODELS[kind].model_validate_json(raw)
    else:
        assert not v2_schemas[kind].is_valid(json.loads(raw))
        with pytest.raises(ValidationError):
            V2_MODELS[kind].model_validate_json(raw)


def test_v2_snapshot_and_update_preserve_source_and_reject_cross_version(v2_schemas, schema):
    raw = (V2 / "examples/valid/snapshot.json").read_bytes()
    snapshot = json.loads(raw)
    legacy_version = dict(snapshot, schema_version=1)
    assert not schema.is_valid(legacy_version)
    with pytest.raises(ValidationError):
        VehiclesSnapshot.model_validate(legacy_version)
    legacy_client = DashboardV1Client()
    assert not legacy_client.accept_snapshot(raw)
    assert not legacy_client.accept_snapshot(json.dumps(legacy_version))

    client = DashboardV2Client()
    assert not client.accept_snapshot(json.dumps(load("examples/valid/snapshot.json")))
    assert client.accept_snapshot(raw)
    expect_cursor = StreamCursor("simulation-lesson", 12, schema_version=2)
    assert client.cursor == expect_cursor
    assert client.cursor.subscription_path == "/api/v2/telemetry/live?stream_id=simulation-lesson&after=12"
    update = json.loads((V2 / "examples/valid/vehicle_update.json").read_bytes())
    with pytest.raises(ValidationError):
        VehicleUpdateV2.model_validate(dict(update, schema_version=2.0))
    wrong_source = dict(update, vehicle=dict(update["vehicle"], source="unknown"))
    assert not v2_schemas["vehicle_update"].is_valid(wrong_source)
    assert client.receive(json.dumps(wrong_source)) == UpdateResult.ERROR
    assert client.cursor is None

    assert client.accept_snapshot(raw)
    assert client.receive(json.dumps(dict(update, schema_version=1))) == UpdateResult.ERROR
    assert client.cursor is None


@pytest.mark.parametrize("source", ["fixture", "recording", "simulation"])
def test_v2_client_recognizes_each_training_source(source):
    snapshot = json.loads((V2 / "examples/valid/snapshot.json").read_bytes())
    snapshot["vehicles"][0]["source"] = source
    client = DashboardV2Client()
    assert client.accept_snapshot(json.dumps(snapshot))
    observation = client.view(datetime.fromisoformat(snapshot["vehicles"][0]["observed_at"]))
    assert observation.platforms[0].platform.source == source


@pytest.mark.anyio
async def test_v2_routes_are_opt_in_and_guard_against_a_mismatched_store():
    async with backend_http(create_app()) as client:
        assert (await client.get("/api/v2/vehicles")).status_code == 404

    initial = VehiclesSnapshotV2.model_validate_json((V2 / "examples/valid/snapshot.json").read_bytes())
    app = create_app(InMemoryVehicleRepositoryV2(initial))
    async with backend_http(app) as client:
        assert (await client.get("/api/v1/vehicles")).status_code == 500
    async with connect(app, "/api/v1/telemetry/live?stream_id=expired&after=0") as socket:
        await socket.closed(code=1011)


@pytest.mark.anyio
async def test_v2_wire_messages_match_shared_schemas(v2_schemas):
    examples = V2 / "examples/valid"
    initial = VehiclesSnapshotV2.model_validate_json((examples / "snapshot.json").read_bytes())
    update = VehicleUpdateV2.model_validate_json((examples / "vehicle_update.json").read_bytes())
    repository = InMemoryVehicleRepositoryV2(initial)
    app = create_app(simulation_repository=repository)
    async with backend_http(app) as client:
        response = await client.get("/api/v2/vehicles")
        assert response.status_code == 200 and response.headers["Cache-Control"] == "no-store"
        assert (await client.post("/api/v2/vehicles", json={})).status_code == 405
        v2_schemas["snapshot"].validate(response.json())
        spec = (await client.get("/openapi.json")).json()
        models = spec["components"]["schemas"]
        assert models["Vehicle"]["properties"]["source"]["enum"] == ["fixture", "recording"]
        assert models["VehicleV2"]["properties"]["source"]["enum"] == ["fixture", "recording", "simulation"]
    repository.replace(update.vehicle)
    async with connect(app, "/api/v2/telemetry/live?stream_id=simulation-lesson&after=12") as socket:
        v2_schemas["vehicle_update"].validate(json.loads(await socket.receive()))
        await socket.disconnect()
    async with connect(app, "/api/v2/telemetry/live?stream_id=expired&after=12") as socket:
        v2_schemas["resync_required"].validate(json.loads(await socket.receive()))
        await socket.closed()


@pytest.mark.parametrize("version,client_type", [(1, DashboardV1Client), (2, DashboardV2Client)])
@pytest.mark.parametrize("field", ["stream_id", "label"])
def test_clients_reject_non_utf8_text_before_display_or_subscription(version, client_type, field):
    examples = ROOT if version == 1 else V2
    snapshot = json.loads((examples / "examples/valid/snapshot.json").read_bytes())
    target = snapshot if field == "stream_id" else snapshot["vehicles"][0]
    target[field] = "invalid\ud800"
    client = client_type()
    assert not client.accept_snapshot(json.dumps(snapshot))
    assert client.cursor is None


@pytest.mark.anyio
@pytest.mark.parametrize("changes", [{"sequence": 14}, {"stream_id": "other"}, {"vehicle": None}, {"schema_version": 1}])
async def test_v2_stream_revalidates_repository_frames(changes):
    initial = VehiclesSnapshotV2.model_validate_json((V2 / "examples/valid/snapshot.json").read_bytes())
    update = VehicleUpdateV2.model_validate_json((V2 / "examples/valid/vehicle_update.json").read_bytes())

    class InvalidSource(InMemoryVehicleRepositoryV2):
        async def next_message(self, stream_id, after):
            return update.model_copy(update=changes)

    app = create_app(simulation_repository=InvalidSource(initial))
    async with connect(app, "/api/v2/telemetry/live?stream_id=simulation-lesson&after=12") as socket:
        await socket.closed(code=1011)


@pytest.mark.anyio
async def test_v2_read_only_stream_releases_waiter_after_client_frame():
    initial = VehiclesSnapshotV2.model_validate_json((V2 / "examples/valid/snapshot.json").read_bytes())
    repo = InMemoryVehicleRepositoryV2(initial)
    app = create_app(simulation_repository=repo)
    async with connect(app, "/api/v2/telemetry/live?stream_id=simulation-lesson&after=12") as socket:
        socket.incoming.put_nowait({"type": "websocket.receive", "text": "{}"})
        await socket.closed(code=1008)
    assert repo.snapshot() == initial
    assert not repo._waiters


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


def training_example(name):
    return next(case["document"] for case in TRAINING_CASES if case["name"] == name)


@pytest.mark.parametrize("line_end", [b"", b"\n", b"\r\n"])
def test_training_intake_reports_hash_and_links_without_confirming_acceptance(tmp_path, capsys, line_end):
    mission = training_example("mission-completed")
    event = training_example("event-system-warning") | {
        "platform_id": mission["platform_id"],
        "mission_id": mission["mission_id"],
    }
    state = training_example("state-disconnected")
    raw = b"\r\n".join(json.dumps(doc).encode() for doc in (event, mission, state)) + line_end
    path = tmp_path / "synthetic.jsonl"
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()

    assert training_intake_main([str(path), "--expected-sha256", digest.upper()]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "scope": "structure-and-references", "acceptance": "not_confirmed", "valid": True,
        "sha256": digest, "dataset_id": "lesson-export", "records": 3,
        "records_by_type": {"event": 1, "mission": 1, "state": 1},
    }
    assert path.read_bytes() == raw


def test_training_intake_rejects_mismatched_hash_before_reading_documents(tmp_path, capsys):
    path = tmp_path / "synthetic.jsonl"
    path.write_bytes(b"intentionally invalid JSON")
    assert training_intake_main([str(path), "--expected-sha256", "0" * 64]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["error"] == "export SHA-256 differs from the expected value"
    assert report["valid"] is False
    assert report["acceptance"] == "not_confirmed"


@pytest.mark.parametrize(("fixture_name", "expected_error"), [
    (None, "export is empty"),
    ("telemetry-numeric-string", "record 1: $.speed_mps"),
    ("mission-completed", "record 1: $.platform_id: unknown platform"),
])
def test_training_intake_rejects_empty_or_incomplete_synthetic_input(tmp_path, capsys, fixture_name, expected_error):
    raw = b"" if fixture_name is None else json.dumps(training_example(fixture_name)).encode()
    path = tmp_path / "synthetic.jsonl"
    path.write_bytes(raw)
    assert training_intake_main([str(path)]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["valid"] is False
    assert report["acceptance"] == "not_confirmed"
    assert report["error"].startswith(expected_error)
    assert report["sha256"] == hashlib.sha256(raw).hexdigest()


@pytest.mark.parametrize("case", TRAINING_CASES, ids=lambda case: case["name"])
def test_training_reader_checks_shared_fixtures(case):
    raw = json.dumps(case["document"], ensure_ascii=False).encode()
    if case["valid"]:
        assert read_document(raw) == case["document"]
    else:
        with pytest.raises(ValueError):
            read_document(raw)


@pytest.mark.parametrize("extension", [
    '"bad":1e500', '"bad":NaN', '"bad":Infinity', '"nested":{"a":1,"a":2}',
    '"bad":"\\ud800"', '"schema_version":1',
])
def test_training_reader_checks_wire_before_projection(extension):
    raw = json.dumps(training_example("event-system-warning"))
    with pytest.raises(ValueError):
        read_document("{" + extension + "," + raw[1:])


def training_wire_number(document, field, token):
    return json.dumps(document | {field: "__numeric_token__"}).replace('"__numeric_token__"', token)


@pytest.mark.parametrize(("field", "token"), [
    ("speed_mps", "1e-9999"), ("speed_mps", "-1e-9999"),
    ("speed_mps", "1e-99999999999999999999"),
    ("battery_pct", "100.00000000000000001"),
    ("heading_deg", "359.99999999999999999"),
    ("speed_mps", '"0.5"'), ("speed_mps", "false"), ("schema_version", "1.0"),
])
def test_training_reader_checks_exact_numbers_before_rounding(field, token):
    frame = training_example("telemetry-dashboard-zero-and-null")
    raw = training_wire_number(frame, field, token)
    with pytest.raises(ValueError, match=rf"record 1: \$\.{field}:"):
        read_dataset([raw], complete=True)


@pytest.mark.parametrize("token", ["0", "-0.0", "-0e+99999999999999999999", "0.12500000000000001", "5e-324"])
def test_training_reader_preserves_representable_values_and_types(token):
    frame = training_example("telemetry-dashboard-zero-and-null")
    raw = training_wire_number(frame, "speed_mps", token)
    expected = json.loads(token)
    validated = read_document(raw)
    assert type(validated["speed_mps"]) is type(expected)
    assert repr(validated["speed_mps"]) == repr(expected)
    assert to_dashboard_vehicle(validated, scene_id=frame["scene_id"])["speed_mps"] == expected


def test_training_reader_checks_exact_range_and_recording_order():
    frame = training_example("telemetry-relative-recording")
    beam = frame["ranges"][0] | {"range_m": "__numeric_token__", "max_range_m": 1}
    raw = json.dumps(frame | {"ranges": [beam]}).replace('"__numeric_token__"', "1.00000000000000001")
    with pytest.raises(ValueError, match=r"ranges\[0\].range_m"):
        read_document(raw)

    later, earlier = (training_wire_number(frame, "elapsed_s", token)
                      for token in ("1.00000000000000002", "1.00000000000000001"))
    with pytest.raises(ValueError, match=r"record 2: \$\.elapsed_s: time moved backwards"):
        read_dataset([later, earlier])


@pytest.mark.parametrize(("status", "index"), [
    ("COMPLETED", 0), ("RUNNING", 1), ("PAUSED", 1), ("IDLE", 2), ("CANCELLED", 2), ("COMPLETED", 1.0),
])
def test_training_mission_checks_route_length_and_index(status, index):
    doc = training_example("mission-completed") | {"status": status, "waypoint_index": index}
    with pytest.raises(ValueError, match="waypoint_index"):
        read_document(json.dumps(doc))


def test_training_reader_checks_ranges_and_recording_order():
    frame = training_example("telemetry-relative-recording")
    beam = frame["ranges"][0]
    for distance in (0, beam["max_range_m"], None):
        read_document(json.dumps(frame | {"ranges": [beam | {"range_m": distance}]}))
    with pytest.raises(ValueError, match=r"ranges\[0\].range_m"):
        read_document(json.dumps(frame | {"ranges": [beam | {"range_m": beam["max_range_m"] + 1}]}))
    later = frame | {"elapsed_s": 1}
    with pytest.raises(ValueError, match="record 2.*elapsed_s"):
        read_dataset(map(json.dumps, [later, frame]))
    # Clocks are independent across scenes and platforms.
    frames = [later, later, frame | {"scene_id": "other"}, frame | {"platform_id": "other"}]
    assert read_dataset(map(json.dumps, frames)) == frames


def test_training_dataset_checks_unique_ids_and_forward_references():
    state = training_example("state-disconnected")
    mission = training_example("mission-completed")
    event = training_example("event-system-warning") | {
        "mission_id": mission["mission_id"], "platform_id": state["platform_id"],
    }
    complete = [event, state, mission]
    assert read_dataset(map(json.dumps, complete), complete=True) == complete
    assert read_dataset([json.dumps(event)]) == [event]
    for records, error in [
        (complete + [mission], "duplicate mission"), (complete + [event], "duplicate event"),
        ([event, state], "unknown mission"), ([event, mission], "unknown platform"),
        ([event, state, state | {"platform_id": "other"}, mission | {"platform_id": "other"}],
         "another platform"),
        (complete + [state | {"dataset_id": "other"}], "mixed datasets"),
    ]:
        with pytest.raises(ValueError, match=error):
            read_dataset(map(json.dumps, records), complete=True)


def test_integrated_lesson_round_trips_without_reordering_or_filling_nulls():
    lesson = json.loads((CHECKOUT / "tests/integration/fixtures/dashboard_lesson.json").read_bytes())
    client = DashboardV1Client()
    context = {"dataset_id": "lesson", "scene_id": "classroom"}
    vehicles = lesson["snapshot"]["vehicles"] + [u["vehicle"] for u in lesson["updates"]]
    wire = [json.dumps(from_dashboard_vehicle(v, **context)) for v in vehicles]
    canonical = read_dataset(wire, complete=True)
    projected = [to_dashboard_vehicle(doc, scene_id=context["scene_id"]) for doc in canonical]
    assert projected == vehicles
    snapshot = lesson["snapshot"]
    size = len(snapshot["vehicles"])
    assert client.accept_snapshot(json.dumps(snapshot | {"vehicles": projected[:size]}))
    for update, vehicle in zip(lesson["updates"], projected[size:], strict=True):
        assert client.receive(json.dumps(update | {"vehicle": vehicle})).name == "APPLIED"
        assert client.cursor.sequence == update["sequence"]
    for change in ({"schema_version": 1.0}, {"type": "command"}, {"source": "simulation"}):
        with pytest.raises(ValueError):
            read_document(json.dumps(canonical[0] | change))


def test_exported_desktop_session_is_self_contained():
    service = OperatorService()
    service.connect("demo-ugv")
    docs = from_session_v1(service.export_snapshot(), scene_id="room", dataset_id="export")
    assert read_dataset(map(json.dumps, docs), complete=True) == docs


@pytest.mark.parametrize(("declared_scene", "error"), [
    pytest.param("synthetic-classroom:1", None, id="matching-world"),
    pytest.param("synthetic-classroom:2", "selected Dashboard scene", id="different-world"),
    pytest.param(None, r"invalid required", id="missing-world"),
])
def test_recorded_lesson_separates_world_context_from_finished_playback(declared_scene, error):
    path = CHECKOUT / "tests/integration/fixtures/dashboard_lesson.json"
    source = path.read_bytes()
    lesson = json.loads(source)
    snapshot, updates = lesson["snapshot"], lesson["updates"]
    context = {"dataset_id": "lesson", "scene_id": "synthetic-classroom:1"}
    vehicles = snapshot["vehicles"] + [update["vehicle"] for update in updates]
    telemetry = [from_dashboard_vehicle(vehicle, **context) for vehicle in vehicles]
    if declared_scene is None:
        del telemetry[-1]["scene_id"]
    else:
        telemetry[-1]["scene_id"] = declared_scene

    def project_lesson():
        documents = read_dataset(map(json.dumps, telemetry), complete=True)
        projected = [to_dashboard_vehicle(doc, scene_id=context["scene_id"]) for doc in documents]
        size = len(snapshot["vehicles"])
        return {"snapshot": snapshot | {"vehicles": projected[:size]}, "updates": [
            update | {"vehicle": vehicle} for update, vehicle in zip(updates, projected[size:], strict=True)
        ]}

    view_lesson = lesson
    if error is None:
        view_lesson = project_lesson()
        assert view_lesson == lesson
    else:
        with pytest.raises(ValueError, match=error):
            project_lesson()

    route = MissionDraft("lesson-uav", (Point(22.5, 50),))
    session = route.prepare(view_lesson).transition(PlaybackEvent.START)
    for update in view_lesson["updates"]:
        session = session.transition(PlaybackEvent.RECORD, sequence=update["sequence"])
    session = session.transition(PlaybackEvent.FINISH)
    assert session.state.status == PlaybackStatus.COMPLETED
    assert session.state.sequence == 16
    assert session.vehicle["position"] == {"x_m": 22.5, "y_m": 50}
    plan = from_route_v1(session.route.to_route_v1(), **context, mission_id="qa-world")
    export = read_document(json.dumps(plan))
    assert export["waypoint_index"] is None
    assert export["status"] is None
    assert path.read_bytes() == source
    assert lesson == json.loads(source)
