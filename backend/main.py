"""Точка сборки локального API. Каждое приложение владеет своей сессией."""

from fastapi import FastAPI
from starlette.types import Lifespan

from .errors import register_error_handlers
from .live import router as live_router
from .vehicles.fixtures import demo_snapshot
from .vehicles.memory import InMemoryVehicleRepository
from .vehicles.repository import TelemetryRepository, VehicleRepository
from .vehicles.router import router


def create_app(
    repository: VehicleRepository | None = None, *, lifespan: Lifespan[FastAPI] | None = None
) -> FastAPI:
    app = FastAPI(
        title="Operator Complex · Dashboard",
        version="1",
        description="Только чтение локальных синтетических и записанных учебных данных.",
        lifespan=lifespan,
    )
    if repository is None:
        repository = InMemoryVehicleRepository(demo_snapshot())
    app.state.vehicle_repository = repository
    register_error_handlers(app)
    app.include_router(router)
    if isinstance(repository, TelemetryRepository):
        app.include_router(live_router)
    return app
