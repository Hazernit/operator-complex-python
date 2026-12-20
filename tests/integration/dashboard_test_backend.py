"""Launch the reference or project Backend in an isolated loopback process."""

import asyncio
from collections import deque
from contextlib import closing, contextmanager
from http.client import HTTPConnection
import json
import multiprocessing
import socket
import sys

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
import uvicorn
from websockets.sync.client import connect


HOST = "127.0.0.1"
SNAPSHOT_PATH = "/api/v1/vehicles"
TIMEOUT = 5
STARTUP_TIMEOUT = 15
REPLAY_LIMIT = 2


class FixtureStream:
    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.replay = deque(maxlen=REPLAY_LIMIT)
        self.subscribers = set()

    def publish(self, event, *, deliver=True):
        vehicle = event["vehicle"]
        assert event["stream_id"] == self.snapshot["stream_id"]
        assert event["sequence"] == self.snapshot["sequence"] + 1
        assert any(row["id"] == vehicle["id"] for row in self.snapshot["vehicles"])
        self.snapshot = self.snapshot | {
            "sequence": event["sequence"],
            "vehicles": [
                vehicle if row["id"] == vehicle["id"] else row
                for row in self.snapshot["vehicles"]
            ],
        }
        self.replay.append(event)
        if deliver:
            self.send(event)

    def send(self, message):
        for subscriber in self.subscribers:
            subscriber.put_nowait(message)

    def resync_message(self, reason):
        return {
            "schema_version": 1,
            "type": "resync_required",
            "stream_id": self.snapshot["stream_id"],
            "reason": reason,
        }

    def change_session(self, snapshot):
        self.snapshot = snapshot
        self.replay.clear()
        self.send(self.resync_message("cursor_unavailable"))
        self.send(None)
        self.subscribers.clear()
        return snapshot["stream_id"]

    def subscribe(self, stream_id, after):
        queue = asyncio.Queue()
        current = self.snapshot["sequence"]
        oldest_cursor = self.replay[0]["sequence"] - 1 if self.replay else current
        if stream_id != self.snapshot["stream_id"] or not oldest_cursor <= after <= current:
            queue.put_nowait(self.resync_message("cursor_unavailable"))
            queue.put_nowait(None)
        else:
            for event in self.replay:
                if event["sequence"] > after:
                    queue.put_nowait(event)
            self.subscribers.add(queue)
        return queue


async def send_frames(websocket, queue):
    while (message := await queue.get()) is not None:
        await websocket.send_json(message)
    await websocket.close(code=1000)


def create_app(stream):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get(SNAPSHOT_PATH)
    async def snapshot():
        return stream.snapshot

    @app.websocket("/api/v1/telemetry/live")
    async def live(websocket: WebSocket, stream_id: str, after: int):
        # Replay capture and live registration share one event loop, with no await between them.
        queue = stream.subscribe(stream_id, after)
        tasks = []
        try:
            await websocket.accept()
            tasks = [
                asyncio.create_task(send_frames(websocket, queue)),
                asyncio.create_task(websocket.receive()),
            ]
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        except WebSocketDisconnect:
            pass
        finally:
            stream.subscribers.discard(queue)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    return app


def reference_app(initial):
    stream = FixtureStream(initial)
    return create_app(stream), {
        "publish": stream.publish,
        "send": stream.send,
        "change_session": stream.change_session,
    }


def project_app(initial, checkout):
    # Import the Backend only inside the child, using the explicitly selected checkout.
    sys.path.insert(0, str(checkout))
    from backend.main import create_app
    from backend.vehicles.memory import InMemoryVehicleRepository, InMemoryVehicleRepositoryV2
    from backend.vehicles.models import Vehicle, VehicleV2, VehiclesSnapshot, VehiclesSnapshotV2

    if initial["schema_version"] == 2:
        vehicle_model = VehicleV2
        repository = InMemoryVehicleRepositoryV2(VehiclesSnapshotV2.model_validate(initial), history_size=REPLAY_LIMIT)
        app = create_app(simulation_repository=repository)
    else:
        vehicle_model = Vehicle
        repository = InMemoryVehicleRepository(VehiclesSnapshot.model_validate(initial), history_size=REPLAY_LIMIT)
        app = create_app(repository)

    def publish(event):
        snapshot = repository.replace(vehicle_model.model_validate(event["vehicle"]))
        assert snapshot.stream_id == event["stream_id"] and snapshot.sequence == event["sequence"]

    def change_session(snapshot):
        vehicles = tuple(vehicle_model.model_validate(row) for row in snapshot["vehicles"])
        return repository.start_session(vehicles).stream_id

    return app, {"publish": publish, "change_session": change_session}


async def serve(control, app, commands):
    server = uvicorn.Server(uvicorn.Config(
        app, ws="websockets-sansio", timeout_graceful_shutdown=2,
        access_log=False, log_level="warning",
    ))
    # Keep the OS-assigned socket open from bind through server shutdown.
    with socket.socket() as listener:
        listener.bind((HOST, 0))
        serving = asyncio.create_task(server.serve(sockets=[listener]))
        try:
            while not server.started:
                if serving.done():
                    await serving
                    raise RuntimeError("Test Backend stopped before startup")
                await asyncio.sleep(0.01)
            control.send(listener.getsockname()[1])
            # The pipe belongs to the test process. No network endpoints publish or control data.
            while not serving.done():
                try:
                    if not control.poll():
                        await asyncio.sleep(0.01)
                        continue
                    operation, args, kwargs = control.recv()
                except (EOFError, BrokenPipeError):
                    # Windows can report the closed parent pipe from poll().
                    break
                control.send(commands[operation](*args, **kwargs))
        finally:
            server.should_exit = True
            await serving


def trace_connections(app, path):
    def log(scope, event):
        record = {
            "event": event,
            "type": scope["type"],
            "method": scope.get("method"),
            "path": scope["path"],
            "client": scope["client"][0],
            "query": scope["query_string"].decode("ascii"),
        }
        with path.open("a", encoding="utf-8") as output:
            output.write(json.dumps(record) + "\n")

    async def traced(scope, receive, send):
        kind = scope["type"]
        if kind in ("http", "websocket"):
            log(scope, "request")
        try:
            await app(scope, receive, send)
        finally:
            if kind == "websocket":
                log(scope, "disconnect")

    return traced


def run_server(control, initial, checkout, trace=None):
    with control:
        app, commands = reference_app(initial) if checkout is None else project_app(initial, checkout)
        if trace is not None:
            app = trace_connections(app, trace)
        asyncio.run(serve(control, app, commands))


def reply(control, timeout):
    if not control.poll(timeout):
        raise TimeoutError("Test Backend did not respond")
    return control.recv()


class LoopbackBackend:
    def __init__(self, process, control):
        self.process = process
        self.control = control
        self.port = reply(control, STARTUP_TIMEOUT)
        self.crashed = False
        self.exit_code = None

    def read_snapshot(self, path=SNAPSHOT_PATH):
        with closing(HTTPConnection(HOST, self.port, timeout=TIMEOUT)) as connection:
            connection.request("GET", path)
            response = connection.getresponse()
            return response.status, response.getheader("Content-Type"), response.read()

    def subscribe(self, cursor):
        return connect(
            f"ws://{HOST}:{self.port}{cursor.subscription_path}",
            proxy=None, open_timeout=TIMEOUT, close_timeout=TIMEOUT,
        )

    def command(self, operation, *args, **kwargs):
        self.control.send((operation, args, kwargs))
        return reply(self.control, TIMEOUT)

    def crash(self):
        self.process.kill()
        self.process.join(TIMEOUT)
        assert not self.process.is_alive()
        self.crashed = True


@contextmanager
def local_backend(initial, checkout=None, *, trace=None):
    context = multiprocessing.get_context("spawn")
    parent, child = context.Pipe()
    with parent, child:
        process = context.Process(target=run_server, args=(child, initial, checkout, trace))
        process.start()
        child.close()
        backend = None
        try:
            backend = LoopbackBackend(process, parent)
            yield backend
        finally:
            parent.close()
            process.join(TIMEOUT)
            if process.is_alive():
                process.kill()
                process.join(TIMEOUT)
                if process.is_alive():
                    raise TimeoutError("Test Backend is still running after kill")
                process.close()
                raise RuntimeError("Test Backend required forced cleanup")
            exit_code = process.exitcode
            process.close()
            if backend is not None:
                backend.exit_code = exit_code
                if not backend.crashed and exit_code != 0:
                    raise RuntimeError(f"Test Backend exited with code {exit_code}")
