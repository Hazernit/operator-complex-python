"""Read-only projections for the training v1 proposal. No I/O or runtime hooks."""

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone

from operator_stub.models import TEST_DATA_SOURCE
from operator_stub.sensor_data import SensorRecording


DASHBOARD_FIELDS = ("source", "label", "observed_at", "position", "heading_deg", "speed_mps", "battery_pct", "link_pct")


def _document(kind: str, dataset_id: str, source: str, **fields) -> dict:
    return {"type": kind, "schema_version": 1, "dataset_id": dataset_id, "source": source, **fields}


def _scene(scene_id: str) -> dict:
    return {"scene_id": scene_id, "coordinate_system": "demo-local"}


def _utc(value: datetime) -> str:
    if value.utcoffset() is None:
        raise ValueError("An explicit time zone is required")
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _heading(degrees: float) -> float:
    heading = degrees % 360.0
    # A tiny negative input can round to 360 after the modulo operation.
    return 0.0 if heading == 360.0 else heading


def _check_dashboard_identity(platform_id: str, source: str) -> None:
    if source not in ("fixture", "recording"):
        raise ValueError("Expected a Dashboard v1 source")
    if not isinstance(platform_id, str) or not platform_id.strip():
        raise ValueError("Expected a nonblank Dashboard v1 platform ID")
    platform_id.encode("utf-8")


def from_dashboard_vehicle(vehicle: dict, *, dataset_id: str, scene_id: str) -> dict:
    """Project a validated Dashboard v1 vehicle from a scene with the same axes."""
    _check_dashboard_identity(vehicle["id"], vehicle["source"])
    fields = {key: vehicle[key] for key in DASHBOARD_FIELDS if key != "source"}
    fields["position"] = _dashboard_point(vehicle["position"])
    return _document("telemetry", dataset_id, vehicle["source"], platform_id=vehicle["id"],
                     elapsed_s=None, ranges=None, **_scene(scene_id), **fields)


def to_dashboard_vehicle(telemetry: dict, *, scene_id: str) -> dict:
    """Project validated telemetry onto the wire vehicle, without inventing a cursor."""
    if (type(telemetry["schema_version"]) is not int
            or telemetry["type"] != "telemetry" or telemetry["schema_version"] != 1
            or telemetry["scene_id"] != scene_id or telemetry["coordinate_system"] != "demo-local"):
        raise ValueError("Expected training v1 telemetry from the selected Dashboard scene")
    _check_dashboard_identity(telemetry["platform_id"], telemetry["source"])
    vehicle = {"id": telemetry["platform_id"], **{key: telemetry[key] for key in DASHBOARD_FIELDS}}
    vehicle["position"] = _dashboard_point(telemetry["position"])
    return vehicle


def _dashboard_point(point: dict | None) -> dict | None:
    return None if point is None else {"x_m": point["x_m"], "y_m": point["y_m"]}


def _telemetry(dataset_id: str, scene_id: str, source: str, platform_id: str, label: str, **fields) -> dict:
    measurements = {
        "observed_at": None, "elapsed_s": None, "position": None, "heading_deg": None,
        "speed_mps": None, "battery_pct": None, "link_pct": None, "ranges": None,
    }
    measurements.update(fields)
    return _document("telemetry", dataset_id, source, platform_id=platform_id, label=label,
                     **_scene(scene_id), **measurements)


def from_sensor_recording(
    recording: SensorRecording, *, dataset_id: str, scene_id: str, platform_id: str,
    label: str, time_zero: datetime | None = None,
) -> Iterator[dict]:
    """Project acquisition frames returned by load_recording, not held playback samples."""
    if time_zero is not None:
        if time_zero.utcoffset() is None:
            raise ValueError("An explicit time zone is required for time_zero")
        time_zero = time_zero.astimezone(timezone.utc)
    for frame in recording.frames:
        readings = [
            {
                "sensor": reading.sensor, "angle_deg": reading.angle_deg,
                "range_m": reading.range_m if reading.hit else None,
                "max_range_m": reading.max_range_m, "fov_deg": reading.fov_deg,
                "x_offset_m": reading.x_offset_m, "y_offset_m": reading.y_offset_m,
                "yaw_offset_deg": reading.yaw_offset_deg,
            }
            for reading in frame.readings
        ]
        observed_at = _utc(time_zero + timedelta(seconds=frame.time_s)) if time_zero is not None else None
        yield _telemetry(
            dataset_id, scene_id, "recording", platform_id, label, observed_at=observed_at,
            elapsed_s=frame.time_s, position={"x_m": frame.pose.x, "y_m": frame.pose.y},
            heading_deg=_heading(frame.pose.heading), ranges=readings,
        )


def _legacy_point(point: dict) -> dict:
    return {"x_m": point["x"], "y_m": point["y"]}


def from_route_v1(route: dict, *, dataset_id: str, scene_id: str, mission_id: str) -> dict:
    """Project a legacy operator-stub-route v1 document for display."""
    if (route.get("format") != "operator-stub-route" or type(route.get("version")) is not int
            or route["version"] != 1 or route.get("coordinate_system") != "demo-local"):
        raise ValueError("Expected operator-stub-route v1 in demo-local coordinates")
    if not isinstance(route.get("points"), list):
        raise ValueError("Expected a list of route points")
    return _document(
        "mission", dataset_id, "recording", **_scene(scene_id), mission_id=mission_id,
        platform_id=route.get("platform_id"), observed_at=None, status=None, waypoint_index=None,
        waypoints=[_legacy_point(point) for point in route["points"]],
    )


def _percent(fields: dict, semantic: str) -> float | None:
    values = [field["value"] for field in fields.values()
              if field.get("semantic") == semantic and field.get("unit") == "%"]
    if len(values) == 1:
        value = values[0]
        if type(value) in (float, int) and 0 <= value <= 100:
            return value
    return None


def from_session_v1(session: dict, *, dataset_id: str, scene_id: str) -> list[dict]:
    """Project a trusted immutable OperatorService export and optional Desktop view."""
    if (type(session.get("schema_version")) is not int or session["schema_version"] != 1
            or session.get("source") != TEST_DATA_SOURCE):
        raise ValueError("Expected a local operator session export v1")
    documents = []
    labels = {}
    for platform in session["platforms"]:
        platform_id, label = platform["id"], platform["name"]
        labels[platform_id] = label
        connected, age = platform["connected"], platform["telemetry_age_s"]
        documents.append(_document(
            "state", dataset_id, "fixture", platform_id=platform_id, observed_at=None,
            connected=connected, mode=platform["mode"], collision=platform["collision"], telemetry_age_s=age,
        ))
        pose = platform["pose"] if age is not None else None
        documents.append(_telemetry(
            dataset_id, scene_id, "fixture", platform_id, label,
            position=_legacy_point(pose) if pose is not None else None,
            heading_deg=_heading(pose["heading"]) if pose is not None else None,
            speed_mps=platform["speed"] if connected and pose is not None else None,
            battery_pct=_percent(platform["fields"], "battery_percent") if pose is not None else None,
            link_pct=_percent(platform["fields"], "link_quality_percent") if pose is not None else None,
        ))
        documents.append(_document(
            "mission", dataset_id, "fixture", **_scene(scene_id), mission_id=f"{platform_id}:mission",
            platform_id=platform_id, observed_at=None, status=platform["mission_status"],
            waypoint_index=platform["waypoint_index"], waypoints=[_legacy_point(point) for point in platform["route"]],
        ))
    for index, event in enumerate(session["events"]):
        documents.append(_document(
            "event", dataset_id, "fixture", event_id=f"event:{index}",
            platform_id=event["platform_id"] or None, mission_id=None,
            occurred_at=_utc(datetime.fromisoformat(event["time"])), level=event["level"], message=event["message"],
        ))
    for platform_id, view in session.get("view", {}).get("recordings", {}).items():
        pose = view["pose"]
        # A recorded view may have a different origin from the simulation or other files.
        documents.append(_telemetry(
            dataset_id, f"{dataset_id}:recording:{platform_id}", "recording", platform_id, labels[platform_id],
            elapsed_s=view["time_s"], position=_legacy_point(pose), heading_deg=_heading(pose["heading"]),
        ))
    return documents
