"""Клиент Dashboard v2 для наблюдений локальной учебной симуляции."""

from .dashboard_client import StreamCursor, UpdateResult, _DashboardClient


__all__ = ["DashboardV2Client", "StreamCursor", "UpdateResult"]


class DashboardV2Client(_DashboardClient):
    schema_version = 2
    sources = ("fixture", "recording", "simulation")
