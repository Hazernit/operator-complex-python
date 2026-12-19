"""Явный профиль запуска Backend с PostgreSQL."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.concurrency import run_in_threadpool

from .main import create_app
from .vehicles.fixtures import demo_snapshot
from .vehicles.postgres import PostgresVehicleRepository, create_postgres_engine


def create_postgres_app() -> FastAPI:
    engine = create_postgres_engine()
    repository = PostgresVehicleRepository(engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            await run_in_threadpool(repository.initialize, demo_snapshot())
            yield
        finally:
            await run_in_threadpool(engine.dispose)

    return create_app(repository, lifespan=lifespan)
