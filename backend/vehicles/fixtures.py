"""Начальные показания трёх объектов из учебной сцены Dashboard v1."""

from uuid import uuid4

from .models import Position, Vehicle, VehiclesSnapshot


def demo_snapshot() -> VehiclesSnapshot:
    observed = "2026-12-12T12:00:01Z"
    return VehiclesSnapshot(
        schema_version=1,
        stream_id=uuid4().hex,
        sequence=0,
        vehicles=(
            Vehicle(
                id="fixture-uav", label="БПЛА", source="fixture", observed_at=observed,
                position=Position(x_m=18, y_m=50), heading_deg=90, speed_mps=1.2,
                battery_pct=85, link_pct=90,
            ),
            Vehicle(
                id="fixture-ugv", label="НРТК", source="fixture", observed_at=observed,
                position=Position(x_m=18, y_m=30), heading_deg=45, speed_mps=0,
                battery_pct=76, link_pct=88,
            ),
            Vehicle(
                id="fixture-usv", label="БЭК", source="fixture", observed_at=None,
                position=None, heading_deg=None, speed_mps=None, battery_pct=None, link_pct=None,
            ),
        ),
    )
