"""Опциональное воспроизведение синтетических показаний на loopback."""

import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timedelta, timezone
from itertools import count

from fastapi import FastAPI

from .main import create_app
from .vehicles.fixtures import demo_snapshot
from .vehicles.memory import InMemoryVehicleRepository


async def _replay(repository: InMemoryVehicleRepository) -> None:
    initial = repository.snapshot().vehicles[0]
    start = datetime(2026, 12, 12, 12, 0, 1, tzinfo=timezone.utc)
    for second in count(1):
        await asyncio.sleep(1)
        observation = start + timedelta(seconds=second)
        repository.replace(initial.model_copy(update={
            "observed_at": observation.isoformat().replace("+00:00", "Z"),
            "battery_pct": 85 - second % 11,
        }))


def create_demo_app() -> FastAPI:
    repository = InMemoryVehicleRepository(demo_snapshot())

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(_replay(repository))
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    return create_app(repository, lifespan=lifespan)
