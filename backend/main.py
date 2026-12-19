"""Точка сборки локального API. Каждое приложение владеет своей сессией."""

from fastapi import FastAPI
from starlette.types import Lifespan

from .errors import register_error_handlers
from .live import live_router
from .recordings import InMemoryRecordings, RecordingRepository
from .recordings_api import recordings_router
from .vehicles.fixtures import demo_snapshot
from .vehicles.memory import InMemoryVehicleRepository
from .vehicles.repository import TelemetryRepository, VehicleRepository
from .vehicles.models import VehiclesSnapshot, VehiclesSnapshotV2
from .vehicles.router import snapshot_router


def create_app(
    repository: VehicleRepository | None = None,
    *,
    simulation_repository: VehicleRepository | None = None,
    recordings: RecordingRepository | None = None,
    lifespan: Lifespan[FastAPI] | None = None,
) -> FastAPI:
    """Монтирует Dashboard v1 и подключает v2 при наличии отдельного источника."""
    app = FastAPI(
        title="Operator Complex · Dashboard",
        version="1",
        description="Только чтение локальных синтетических и записанных учебных данных.",
        lifespan=lifespan,
    )
    if repository is None:
        repository = InMemoryVehicleRepository(demo_snapshot())
    register_error_handlers(app)
    app.include_router(snapshot_router(repository, 1, VehiclesSnapshot))
    app.include_router(recordings_router(InMemoryRecordings.packaged() if recordings is None else recordings))
    if isinstance(repository, TelemetryRepository):
        app.include_router(live_router(repository, 1))
    if simulation_repository is not None:
        app.include_router(snapshot_router(simulation_repository, 2, VehiclesSnapshotV2))
        if isinstance(simulation_repository, TelemetryRepository):
            app.include_router(live_router(simulation_repository, 2))
    return app
