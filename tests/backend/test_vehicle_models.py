import pytest
from pydantic import ValidationError

from backend.vehicles.fixtures import demo_snapshot
from backend.vehicles.models import Vehicle, VehiclesSnapshot


@pytest.mark.parametrize("change", [
    {"schema_version": 2}, {"schema_version": True}, {"schema_version": 1.0}, {"schema_version": "1"},
    {"stream_id": " \t"}, {"stream_id": "\x1c"}, {"stream_id": 1}, {"sequence": True}, {"sequence": -1},
    {"sequence": 1.0}, {"sequence": "0"}, {"vehicles": None}, {"vehicles": {}},
])
def test_invalid_envelope(change):
    with pytest.raises(ValidationError):
        VehiclesSnapshot.model_validate(demo_snapshot().model_dump(mode="json") | change)


def test_different_labels_do_not_make_duplicate_ids_valid():
    data = demo_snapshot().model_dump(mode="json")
    data["vehicles"][1]["id"] = data["vehicles"][0]["id"]
    with pytest.raises(ValidationError, match="id"):
        VehiclesSnapshot.model_validate(data)


@pytest.mark.parametrize("change", [
    {"id": ""}, {"id": " \t"}, {"id": "\x1c"}, {"label": None}, {"label": "\ud800"}, {"source": "other"},
    {"observed_at": 0}, {"observed_at": "20261212T120001Z"},
    {"observed_at": "2026-02-29T12:00:00Z"}, {"observed_at": "2026-12-12T12:00:00+00:00"},
    {"observed_at": "2026-12-12T12:00:00Z\n"}, {"position": {"x_m": 1}},
    {"position": {"x_m": True, "y_m": 0}}, {"position": {"x_m": None, "y_m": 0}},
    {"position": {"x_m": -1, "y_m": float("inf")}}, {"heading_deg": -1}, {"heading_deg": 360},
    {"speed_mps": -0.01}, {"speed_mps": "0"}, {"speed_mps": 10**400},
    {"speed_mps": float("nan")}, {"battery_pct": True}, {"battery_pct": -1},
    {"battery_pct": 100.1}, {"link_pct": 101}, {"link_pct": -1},
])
def test_invalid_reading_rejects_complete_snapshot(change):
    data = demo_snapshot().model_dump(mode="json")
    data["vehicles"][0].update(change)
    with pytest.raises(ValidationError):
        VehiclesSnapshot.model_validate(data)


def test_missing_keys_are_different_from_null():
    data = demo_snapshot().model_dump(mode="json")
    missing = data["vehicles"][2]
    for key in missing:
        with pytest.raises(ValidationError, match=key):
            Vehicle.model_validate({k: v for k, v in missing.items() if k != key})
    for key in data:
        with pytest.raises(ValidationError, match=key):
            VehiclesSnapshot.model_validate({k: v for k, v in data.items() if k != key})


def test_recording_keeps_utc_precision_and_zeros_and_ignores_extensions():
    record = {
        "id": "recording-01", "label": "", "source": "recording",
        "observed_at": "2024-02-29T23:59:59.1234567Z", "position": {"x_m": 0, "y_m": -1.5},
        "heading_deg": 359.999, "speed_mps": 0, "battery_pct": 0, "link_pct": 100,
    }
    data = {"schema_version": 1, "stream_id": "lesson 1/a", "sequence": 12, "vehicles": [record]}
    snapshot = VehiclesSnapshot.model_validate(
        dict(data, future=True, vehicles=[dict(record, future=True, position=dict(record["position"], z=0))])
    )
    assert snapshot.model_dump(mode="json") == data
    assert VehiclesSnapshot.model_validate_json(snapshot.model_dump_json()) == snapshot
