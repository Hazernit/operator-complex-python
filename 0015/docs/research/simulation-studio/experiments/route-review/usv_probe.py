"""One fixed synthetic snapshot per case. Run from the repository root."""
from __future__ import annotations

import ast
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple


# Exact inputs at 2e34eb0, 07e36fb and 649cf37. No application import.
PINS = {
    "operator_stub/service.py": "69e7a353db6a8327899a0c43a6394a4e8809d3e77d96b5067ccb3e385f5bd45d",
    "operator_stub/world.py": "b6f093583357ed7fc5362b1e7b76a18c14cb984f38080102a55e95f9e717575b",
    "operator_stub/motion.py": "74aa88fe70d44f57825a79abfb5786ad721ba0f7127c5dfed80b526a0c32f060",
    "operator_stub/models.py": "4a80fdc7042df71dcb6fe5e936c0efaa84a7855cda4fbaa97adf3d9d4a47c78c",
    "config/demo_platforms.json": "dddadb9e4e445d13ddbeb5b56150244dceb5fd640171a24b728c89bee721bb21",
}


def pinned(path):
    data = Path(path).read_bytes()
    if sha256(data).hexdigest() != PINS[path]:
        raise ValueError(f"{path}: unexpected SHA-256, check revision and line endings")
    return data.decode("utf-8")


class Pose(NamedTuple):
    x: float
    y: float
    heading: float = 0


class Point(NamedTuple):
    x: float
    y: float


def usv_pose(config):
    spec, = (p for p in config["platforms"] if p["kind"] == "БЭК")
    return Pose(**spec["initial_pose"])


def load_probe():
    service = ast.parse(pinned("operator_stub/service.py"))
    models = ast.parse(pinned("operator_stub/models.py"))
    world = ast.parse(pinned("operator_stub/world.py"))
    motion = ast.parse(pinned("operator_stub/motion.py"))
    bundled = json.loads(pinned("config/demo_platforms.json"))

    config, = (n for n in service.body if isinstance(n, ast.AnnAssign)
               and n.target.id == "DEFAULT_CONFIG")
    default = ast.literal_eval(config.value)
    radius, = (n.value for n in ast.walk(motion) if isinstance(n, ast.Assign)
               and any(isinstance(t, ast.Attribute) and t.attr == "radius" for t in n.targets))
    margin = ast.literal_eval(radius.func.value)["БЭК"]
    symbols = {n.targets[0].id: ast.literal_eval(n.value) for n in models.body
              if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
              and n.targets[0].id in ("MISSION_COMPLETED", "MISSION_RUNNING", "TEST_DATA_SOURCE")}
    cls, = (n for n in service.body if isinstance(n, ast.ClassDef) and n.name == "OperatorService")
    advance, = (n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "_advance_mission")
    export, = (n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "export_snapshot")
    free, = (n for n in world.body if isinstance(n, ast.FunctionDef) and n.name == "is_free")
    constants = [n for n in world.body if isinstance(n, ast.Assign)]
    # Only three original functions and world literals are compiled. No imports,
    # constructors, service loop, adapter, transport or physics engine are loaded.
    scope = {"__builtins__": dict(any=any, len=len, min=min, max=max, abs=abs, list=list),
             "math": math, **symbols}
    module = ast.Module(body=[*constants, free, advance, export], type_ignores=[])
    exec(compile(module, "<pinned functions>", "exec"), scope)
    return scope, margin, usv_pose(default), usv_pose(bundled)


class Sink:
    """Only logs call names. No transport, commands, clock or model."""
    def __init__(self):
        self.calls = []

    def halt(self):
        self.calls.append("halt")

    def set_velocity(self, *_):
        self.calls.append("set_velocity")


def fixtures(default, bundled):
    start, end = Pose(30, 20), Point(30, 20)
    route = (Point(32.1, 20), end)
    a, b = Point(*default[:2]), Point(*bundled[:2])
    # name, pose, ordered targets, speed, expected index, expected first target geometry.
    # "margin" means a free centre but a rejected pose under the model's 1 m rule.
    return [
        ("audit", start, route, 0, 2, "blocked"),
        ("cli_default", default, route, 0, 0, "blocked"),
        ("json_profile", bundled, route, 0, 0, "blocked"),
        ("margin_only", start, (Point(31.5, 20), end), 0, 2, "margin"),
        ("margin_contact", start, (Point(31, 20), end), 0, 2, "margin"),
        ("blocked_as_final", start, route[:1], 0, 0, "blocked"),
        ("margin_as_final", Pose(30.9, 20), (Point(31.5, 20),), 0, 1, "margin"),
        ("free_final", default, (a,), 0, 1, "clear"),
        ("free_repeated", bundled, (b, b), 0, 2, "clear"),
        ("intermediate_limit", default, (Point(20.5, 10), a), 0, 2, "clear"),
        ("intermediate_over", default, (Point(20.500001, 10), a), 0, 0, "clear"),
        ("final_limits", Pose(1.2, 10), (Point(2, 10),), 0.85, 1, "clear"),
        ("final_too_far", Pose(1.2, 10), (Point(2.000001, 10),), 0.85, 0, "clear"),
        ("final_too_fast", Pose(1.2, 10), (Point(2, 10),), 0.850001, 0, "clear"),
        ("fast_intermediate", start, route, 0.850001, 1, "blocked"),
        ("decimal_boundary", start, (Point(30.8, 20),), 0, 0, "clear"),
    ]


def run():
    code, radius, default, bundled = load_probe()
    free = code["is_free"]

    def geometry(p):
        return "blocked" if not free(*p) else "clear" if free(*p, radius) else "margin"

    results = []
    audit_export = None
    for name, pose, route, speed, count, first in fixtures(default, bundled):
        events, sink = [], Sink()
        info = SimpleNamespace(kind="БЭК", id="synthetic", name="БЭК",
                               source=code["TEST_DATA_SOURCE"], description="Синтетический снимок",
                               capabilities=("mission",))
        state = SimpleNamespace(info=info, pose=pose, speed=speed, yaw_rate_deg_s=0, route=route,
                                waypoint_index=0, mission_status=code["MISSION_RUNNING"],
                                connected=True, collision=False, fields={}, telemetry_age_s=0,
                                mode="Тестовая миссия")
        collector = SimpleNamespace(note=lambda _, msg: events.append(msg))
        code["_advance_mission"](collector, state, sink)
        complete = count == len(route)
        expected = "COMPLETED" if complete else "RUNNING"
        actual_geometry = [geometry(p) for p in route]
        if not (free(pose.x, pose.y, radius) and actual_geometry[0] == first
                and all(g == "clear" for g in actual_geometry[1:])
                and state.pose == pose and state.route == route
                and state.waypoint_index == count and state.mission_status == expected
                and sink.calls == (["halt"] if complete else ["set_velocity"])
                and len(events) == count + int(complete)):
            raise AssertionError((name, state, events, sink.calls, actual_geometry))
        if name == "audit":
            # Event text comes from the real method. Use an arbitrary fixed clock
            # and synthetic metadata, not the current time or a live connection.
            time = datetime(2000, 1, 1, tzinfo=timezone.utc)
            collector.events = [SimpleNamespace(message=msg, time=time, platform_id=info.id,
                                                level="INFO") for msg in events]
            collector.platforms = {info.id: state}
            collector.WIDTH, collector.HEIGHT = code["WIDTH"], code["HEIGHT"]
            audit_export = code["export_snapshot"](collector)
            record, = audit_export["platforms"]
            if not (audit_export["schema_version"] == 1 and record["mission_status"] == "COMPLETED"
                    and record["waypoint_index"] == 2 and record["collision"] is False
                    and record["route"] == [p._asdict() for p in route]
                    and record["pose"] == pose._asdict() and record["speed"] == 0
                    and [e["message"] for e in audit_export["events"]] == events):
                raise AssertionError(audit_export)
        results.append({
            "case": name, "pose_xy_heading": pose, "input_speed_m_s": speed, "targets_xy": route,
            "distance_m": [math.dist(pose[:2], p) for p in route], "geometry": actual_geometry,
            "index": state.waypoint_index, "status": state.mission_status,
            "intercepted": sink.calls, "events": events,
        })
    return {"scope": "synthetic single snapshot, fixed pose, no model step",
            "source_sha256": PINS, "margin_m": radius, "passed": len(results),
            "audit_export_synthetic_clock": audit_export, "cases": results}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2, allow_nan=False))
