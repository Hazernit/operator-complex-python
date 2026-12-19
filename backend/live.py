"""Read-only WebSocket transport for the local telemetry repository."""

import asyncio
import logging
from typing import Annotated

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from pydantic import Field, TypeAdapter

from .vehicles.models import ResyncRequired, ResyncRequiredV2, VehicleUpdate, VehicleUpdateV2
from .vehicles.repository import TelemetryRepository


SEND_TIMEOUT_SECONDS = 10
logger = logging.getLogger(__name__)
message_adapters = {
    1: TypeAdapter(Annotated[VehicleUpdate | ResyncRequired, Field(discriminator="type")]),
    2: TypeAdapter(Annotated[VehicleUpdateV2 | ResyncRequiredV2, Field(discriminator="type")]),
}


async def _watch_client(websocket: WebSocket) -> int | None:
    try:
        message = await websocket.receive()
    except (WebSocketDisconnect, OSError):
        return None
    if message["type"] == "websocket.receive":
        return 1008  # Application data flows from server to client only.
    return None


async def _close(websocket: WebSocket, code: int) -> None:
    try:
        async with asyncio.timeout(SEND_TIMEOUT_SECONDS):
            await websocket.close(code=code)
    except (TimeoutError, WebSocketDisconnect, OSError):
        pass


async def _send_updates(
    websocket: WebSocket, repository: TelemetryRepository, stream_id: str, after: int, version: int,
) -> int | None:
    message_adapter = message_adapters[version]
    while True:
        try:
            message = message_adapter.validate_python(await repository.next_message(stream_id, after))
            if isinstance(message, (VehicleUpdate, VehicleUpdateV2)):
                if message.stream_id != stream_id or message.sequence != after + 1:
                    raise ValueError("Telemetry repository returned a discontinuous cursor")
        except OSError:
            return 1013
        except Exception as error:
            logger.error("Telemetry repository failed (%s)", type(error).__name__)
            return 1011

        try:
            async with asyncio.timeout(SEND_TIMEOUT_SECONDS):
                await websocket.send_text(message.model_dump_json())
        except TimeoutError:
            return 1013
        except (WebSocketDisconnect, OSError):
            return None
        if isinstance(message, (ResyncRequired, ResyncRequiredV2)):
            return 1000
        after = message.sequence


def live_router(repository: TelemetryRepository, version: int) -> APIRouter:
    router = APIRouter()

    @router.websocket(f"/api/v{version}/telemetry/live")
    async def live(
        websocket: WebSocket,
        stream_id: Annotated[str, Query(pattern=r"\S")],
        after: Annotated[str, Query(pattern=r"^[0-9]+$")],
    ) -> None:
        try:
            sequence = int(after)
        except ValueError:
            await websocket.close(code=1008)
            return
        try:
            await websocket.accept()
        except (WebSocketDisconnect, OSError):
            return
        async with asyncio.TaskGroup() as tasks:
            sending = tasks.create_task(_send_updates(websocket, repository, stream_id, sequence, version))
            receiving = tasks.create_task(_watch_client(websocket))
            done, pending = await asyncio.wait((sending, receiving), return_when=asyncio.FIRST_COMPLETED)
            for task in pending:
                task.cancel()
        code = receiving.result() if receiving in done else sending.result()
        if code is not None:
            await _close(websocket, code=code)

    return router
