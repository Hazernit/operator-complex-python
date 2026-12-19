"""Клиент Dashboard v1 для учебных фикстур и записей."""

from .dashboard_client import StreamCursor, UpdateResult, _DashboardClient


LIVE_PATH = "/api/v1/telemetry/live"
__all__ = ["DashboardV1Client", "LIVE_PATH", "StreamCursor", "UpdateResult"]


class DashboardV1Client(_DashboardClient):
    schema_version = 1
    sources = ("fixture", "recording")
