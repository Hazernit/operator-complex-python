"""Read-only WebSocket transport for the local telemetry repository."""

import asyncio
from typing import Annotated

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from .vehicles.repository import TelemetryRepository


SEND_TIMEOUT_SECONDS = 10
router = APIRouter()


async def _watch_disconnect(websocket: WebSocket) -> None:
    # Read incoming frames to observe client disconnects.
    while (await websocket.receive())["type"] != "websocket.disconnect":
        pass


async def _close(websocket: WebSocket, code: int) -> None:
    try:
        async with asyncio.timeout(SEND_TIMEOUT_SECONDS):
            await websocket.close(code=code)
    except (TimeoutError, WebSocketDisconnect, OSError):
        pass


async def _send_updates(
    websocket: WebSocket, repository: TelemetryRepository, stream_id: str, after: int
) -> None:
    try:
        while True:
            message = await repository.next_message(stream_id, after)
            async with asyncio.timeout(SEND_TIMEOUT_SECONDS):
                await websocket.send_text(message.model_dump_json())
            if message.type == "resync_required":
                await _close(websocket, code=1000)
                return
            after = message.sequence
    except TimeoutError:
        await _close(websocket, code=1013)
    except (WebSocketDisconnect, OSError):
        pass


@router.websocket("/api/v1/telemetry/live")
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
    repository: TelemetryRepository = websocket.app.state.vehicle_repository
    try:
        await websocket.accept()
    except (WebSocketDisconnect, OSError):
        return
    async with asyncio.TaskGroup() as tasks:
        sending = tasks.create_task(_send_updates(websocket, repository, stream_id, sequence))
        receiving = tasks.create_task(_watch_disconnect(websocket))
        _, pending = await asyncio.wait((sending, receiving), return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
