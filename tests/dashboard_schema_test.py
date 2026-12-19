"""Offline pytest suite. Dependencies live in tests/requirements-contracts.txt."""

import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
import pytest
from referencing import Registry, Resource

from operator_stub.dashboard_v1 import DashboardV1Client, UpdateResult


ROOT = Path(__file__).resolve().parents[1] / "contracts/dashboard/v1"
KINDS = ("vehicle", "snapshot", "vehicle_update", "resync_required")
ENVELOPES = KINDS[1:]


def example(name):
    return json.loads((ROOT / "examples" / f"{name}.json").read_bytes())


@pytest.fixture(scope="module")
def schemas():
    registry = Registry()
    documents = {}
    for kind in KINDS:
        schema = json.loads((ROOT / f"{kind}.schema.json").read_bytes())
        Draft202012Validator.check_schema(schema)
        registry = registry.with_resource(schema["$id"], Resource.from_contents(schema))
        documents[kind] = schema
    checker = FormatChecker(formats=["date-time"])
    return {
        kind: Draft202012Validator(doc, registry=registry, format_checker=checker)
        for kind, doc in documents.items()
    }


@pytest.mark.parametrize("path", sorted((ROOT / "examples").glob("*/*.json")), ids=lambda p: p.stem)
def test_examples(schemas, path):
    kind = path.stem.split("-")[0]
    value = json.loads(path.read_bytes())
    if path.parent.name == "invalid":
        assert not schemas[kind].is_valid(value)
    else:
        # Duplicate IDs and gaps require context beyond structural validation.
        schemas[kind].validate(value)


@pytest.mark.parametrize("kind", KINDS)
def test_required_fields_and_forward_compatibility(schemas, kind):
    original = example(f"valid/{kind}")
    validator = schemas[kind]
    validator.validate(dict(original, extension={"future": True}))
    for key in original:
        incomplete = original.copy()
        del incomplete[key]
        assert not validator.is_valid(incomplete), key


@pytest.mark.parametrize("kind", ENVELOPES)
@pytest.mark.parametrize("change", [
    {"schema_version": 2}, {"schema_version": True}, {"schema_version": "1"},
    {"stream_id": " \t"}, {"stream_id": None}, {"stream_id": 1},
])
def test_bad_envelope(schemas, kind, change):
    assert not schemas[kind].is_valid(example(f"valid/{kind}") | change)


@pytest.mark.parametrize("kind", ["snapshot", "vehicle_update"])
@pytest.mark.parametrize("sequence", [-1, 1.5, True, None, "1"])
def test_bad_sequence(schemas, kind, sequence):
    assert not schemas[kind].is_valid(dict(example(f"valid/{kind}"), sequence=sequence))


@pytest.mark.parametrize("kind", ["vehicle_update", "resync_required"])
def test_message_type_is_fixed(schemas, kind):
    assert not schemas[kind].is_valid(dict(example(f"valid/{kind}"), type="unknown"))


@pytest.mark.parametrize("change", [
    {"id": ""}, {"id": "  "}, {"id": 0}, {"label": None}, {"source": "other"},
    {"observed_at": "2026-12-12T12:00:00+00:00"}, {"observed_at": "2026-12-12T12:00:00"},
    {"observed_at": "2026-12-12T12:00:00Z\n"}, {"observed_at": 0},
    {"position": {"x_m": None, "y_m": 0}},
    {"position": {"x_m": 0, "y_m": False}}, {"position": [1, 2]},
    {"heading_deg": -0.01}, {"heading_deg": 360}, {"speed_mps": -0.01},
    {"speed_mps": "0"}, {"battery_pct": True}, {"link_pct": "100"},
    {"battery_pct": -0.01}, {"battery_pct": 100.01}, {"link_pct": -0.01}, {"link_pct": 100.01},
])
def test_bad_vehicle_rejected_by_both_envelopes_and_client(schemas, change):
    vehicle = example("valid/vehicle_update")["vehicle"] | change
    snapshot = dict(example("valid/snapshot"), vehicles=[vehicle])
    update = dict(example("valid/vehicle_update"), vehicle=vehicle)
    assert not schemas["vehicle"].is_valid(vehicle)
    assert not schemas["snapshot"].is_valid(snapshot)
    assert not schemas["vehicle_update"].is_valid(update)
    client = DashboardV1Client()
    assert not client.accept_snapshot(json.dumps(snapshot))
    assert client.accept_snapshot(json.dumps(example("valid/snapshot")))
    assert client.receive(json.dumps(update)) == UpdateResult.ERROR


def test_limits_utc_and_extensions(schemas):
    record = dict(example("valid/vehicle"), label="", link_pct=0, battery_pct=100,
                  heading_deg=359.999, observed_at="2024-02-29T23:59:59.123Z", extra=0)
    record["position"]["extra"] = True
    snapshot = dict(example("valid/snapshot-empty"), vehicles=[record], extra=None)
    schemas["snapshot"].validate(snapshot)
    assert DashboardV1Client().accept_snapshot(json.dumps(snapshot))
    snapshot["vehicles"].append(record.copy())
    assert not schemas["snapshot"].is_valid(snapshot)


@pytest.mark.parametrize("key,value", [("schema_version", 1.0), ("sequence", 12.0)])
def test_send_plain_integer_tokens_for_desktop(schemas, key, value):
    snapshot = example("valid/snapshot") | {key: value}
    schemas["snapshot"].validate(snapshot)  # Integral value, different JSON token.
    assert not DashboardV1Client().accept_snapshot(json.dumps(snapshot))


def test_publish_canonical_time_even_if_client_accepts_compact_iso(schemas):
    snapshot = example("valid/snapshot")
    snapshot["vehicles"][0]["observed_at"] = "20261212T120001Z"
    assert not schemas["snapshot"].is_valid(snapshot)
    assert DashboardV1Client().accept_snapshot(json.dumps(snapshot))
