"""Private, read-only Dashboard v1 session for the Desktop telemetry window."""

import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
import json
import math
import os
import socket
import threading

from fastapi import FastAPI
import uvicorn

from .main import create_app
from .vehicles.fixtures import demo_snapshot
from .vehicles.memory import InMemoryVehicleRepository
from .vehicles.models import Position


async def replay(repository: InMemoryVehicleRepository):
    initial = repository.snapshot().vehicles
    tick = 0
    while True:
        observed = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        for index, row in enumerate(initial):
            angle = tick * 0.05 + index * 2
            repository.replace(row.model_copy(update={
                "observed_at": observed,
                "position": Position(x_m=45 + math.sin(angle) * 28, y_m=50 - index * 20),
                "speed_mps": abs(math.cos(angle) * 2.8),
                "heading_deg": 90 if math.cos(angle) >= 0 else 270,
                "battery_pct": 92 - index * 9 - (tick // 6) % 12,
                "link_pct": 88 + index * 3,
            }))
        tick += 1
        await asyncio.sleep(0.5)


def create_desktop_demo() -> FastAPI:
    repository = InMemoryVehicleRepository(demo_snapshot())

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(replay(repository))
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    return create_app(repository, lifespan=lifespan)


def main():
    server = uvicorn.Server(uvicorn.Config(
        create_desktop_demo(), ws="websockets-sansio", access_log=False,
        log_level="warning", timeout_graceful_shutdown=1,
    ))

    def watch_parent():
        try:
            os.read(0, 1)
        finally:
            server.should_exit = True

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        threading.Thread(target=watch_parent, daemon=True).start()
        # The address is only a rendezvous point. Readiness requires a valid REST snapshot and WS.
        os.write(1, (json.dumps({"port": listener.getsockname()[1]}) + "\n").encode("ascii"))
        server.run(sockets=[listener])


if __name__ == "__main__":
    main()
