import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
import json
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import pytest

from backend import live
from backend.main import create_app
from backend.vehicles.memory import InMemoryVehicleRepository
from backend.vehicles.models import Vehicle, VehiclesSnapshot, VehicleUpdate
from operator_stub.dashboard_data import DashboardConnection, DashboardStatus
from operator_stub.dashboard_v1 import DashboardV1Client, UpdateResult


EXAMPLES = Path(__file__).resolve().parents[2] / "contracts/dashboard/v1/examples/valid"


@pytest.fixture
def initial():
    return VehiclesSnapshot.model_validate_json((EXAMPLES / "snapshot.json").read_bytes())


@pytest.fixture
def vehicle_13():
    return VehicleUpdate.model_validate_json((EXAMPLES / "vehicle_update.json").read_bytes()).vehicle


@pytest.fixture
def anyio_backend():
    return "asyncio"


pytestmark = pytest.mark.anyio


class Socket:
    """ASGI connection with explicit barriers for handshake and send backpressure."""

    def __init__(self, app, path, *, before_send=None):
        url = urlsplit(path)
        scope = {
            "type": "websocket",
            "asgi": {"version": "3.0", "spec_version": "2.4"},
            "scheme": "ws",
            "path": url.path,
            "query_string": url.query.encode(),
            "headers": [],
            "subprotocols": [],
            "client": ("127.0.0.1", 12345),
            "server": ("127.0.0.1", 8000),
        }
        self.incoming = asyncio.Queue()
        self.outgoing = asyncio.Queue()
        self.before_send = before_send
        self.incoming.put_nowait({"type": "websocket.connect"})
        self.task = asyncio.create_task(app(scope, self.incoming.get, self.send))

    async def send(self, message):
        if self.before_send is not None:
            await self.before_send(message)
        await self.outgoing.put(message)

    async def accepted(self):
        assert (await self.outgoing.get())["type"] == "websocket.accept"

    async def receive(self):
        message = await self.outgoing.get()
        assert message["type"] == "websocket.send"
        return message["text"]

    async def closed(self, code=1000):
        message = await self.outgoing.get()
        assert message["type"] == "websocket.close"
        assert message["code"] == code
        await self.task

    async def disconnect(self):
        self.incoming.put_nowait({"type": "websocket.disconnect", "code": 1000})
        await self.task

    async def cancel_if_open(self):
        if not self.task.done():
            self.task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await self.task


@asynccontextmanager
async def connect(app, path, *, before_send=None):
    async with asyncio.timeout(5):
        socket = Socket(app, path, before_send=before_send)
        try:
            await socket.accepted()
            yield socket
        finally:
            await socket.cancel_if_open()


@asynccontextmanager
async def backend_http(app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1"
    ) as client:
        yield client


async def get_snapshot(http, dashboard):
    response = await http.get("/api/v1/vehicles")
    response.raise_for_status()
    assert dashboard.accept_snapshot(response.content)
    return response.json()


async def expect_update(socket, dashboard, sequence):
    frame = await socket.receive()
    assert dashboard.receive(frame) is UpdateResult.APPLIED
    update = json.loads(frame)
    assert update["sequence"] == sequence
    assert update["type"] == "vehicle_update"
    assert dashboard.cursor.sequence == sequence
    return update


async def expect_resync(socket, dashboard, stream_id):
    frame = await socket.receive()
    assert json.loads(frame) == {
        "schema_version": 1,
        "type": "resync_required",
        "stream_id": stream_id,
        "reason": "cursor_unavailable",
    }
    assert dashboard.receive(frame) is UpdateResult.RESYNC
    assert dashboard.cursor is None
    await socket.closed()


@pytest.mark.parametrize("blocked_message", ("websocket.accept", "websocket.send"))
async def test_rest_replay_and_event_published_during_connect(initial, vehicle_13, blocked_message):
    repo = InMemoryVehicleRepository(initial)
    app = create_app(repo)
    dashboard = DashboardV1Client()
    sending_history = asyncio.Event()
    release_history = asyncio.Event()

    async def hold_first_frame(message):
        if message["type"] == blocked_message and not sending_history.is_set():
            sending_history.set()
            await release_history.wait()

    async with backend_http(app) as http:
        snapshot = await get_snapshot(http, dashboard)
        assert snapshot["sequence"] == 12
        assert len(snapshot["vehicles"]) == 3
        assert repo.replace(vehicle_13).sequence == 13
        async with asyncio.timeout(5):
            ws = Socket(app, dashboard.cursor.subscription_path, before_send=hold_first_frame)
            vehicle_14 = vehicle_13.model_copy(update={
                "observed_at": "2026-12-12T12:00:03Z", "position": None,
                "heading_deg": None, "battery_pct": 0, "link_pct": None,
            })
            try:
                await sending_history.wait()
                assert repo.replace(vehicle_14).sequence == 14
                release_history.set()
                await ws.accepted()
                update_13 = await expect_update(ws, dashboard, 13)
                update_14 = await expect_update(ws, dashboard, 14)
                assert update_13["vehicle"] == vehicle_13.model_dump(mode="json")
                assert update_14["vehicle"] == vehicle_14.model_dump(mode="json")
                latest = (await http.get("/api/v1/vehicles")).json()
                assert latest["sequence"] == 14
                assert latest["vehicles"][0] == update_14["vehicle"]
                await asyncio.to_thread(repo.replace, vehicle_13)
                await expect_update(ws, dashboard, 15)
                await ws.disconnect()
            finally:
                await ws.cancel_if_open()


async def test_client_ignores_duplicate_and_resyncs_on_gap(initial, vehicle_13):
    repo = InMemoryVehicleRepository(initial)
    app = create_app(repo)
    dashboard = DashboardV1Client()
    async with backend_http(app) as http:
        await get_snapshot(http, dashboard)
        async with connect(app, dashboard.cursor.subscription_path) as ws:
            repo.replace(vehicle_13)
            raw = await ws.receive()
            assert dashboard.receive(raw) is UpdateResult.APPLIED
            assert dashboard.receive(raw) is UpdateResult.IGNORED
            assert dashboard.cursor.sequence == 13
            assert dashboard.receive(json.dumps(json.loads(raw) | {"sequence": 15})) is UpdateResult.RESYNC
            assert dashboard.cursor is None
            await ws.disconnect()
        assert (await get_snapshot(http, dashboard))["sequence"] == 13
        async with connect(app, dashboard.cursor.subscription_path) as ws:
            assert repo.replace(vehicle_13).sequence == 14
            await expect_update(ws, dashboard, 14)


async def test_new_session_ends_active_and_old_subscriptions(initial, vehicle_13):
    repo = InMemoryVehicleRepository(initial)
    app = create_app(repo)
    active = DashboardV1Client()
    reconnecting = DashboardV1Client()
    async with backend_http(app) as http:
        await get_snapshot(http, active)
        await get_snapshot(http, reconnecting)
        async with connect(app, active.cursor.subscription_path) as ws:
            with pytest.raises(ValueError):
                repo.replace(vehicle_13.model_copy(update={"id": "new-platform"}))
            assert repo.snapshot().sequence == 12
            session = repo.start_session((vehicle_13,))
            assert session.stream_id != initial.stream_id
            await expect_resync(ws, active, session.stream_id)
        async with connect(app, reconnecting.cursor.subscription_path) as ws:
            await expect_resync(ws, reconnecting, session.stream_id)
        snapshot = await get_snapshot(http, active)
        assert snapshot["stream_id"] == session.stream_id
        assert snapshot["sequence"] == 0
        assert snapshot["vehicles"] == [vehicle_13.model_dump(mode="json")]
        async with connect(app, active.cursor.subscription_path) as ws:
            repo.replace(vehicle_13)
            await expect_update(ws, active, 1)


@pytest.mark.parametrize("requested_after", (12, 16))
async def test_unavailable_cursor_requires_new_snapshot(initial, vehicle_13, requested_after):
    repo = InMemoryVehicleRepository(initial, history_size=2)
    app = create_app(repo)
    dashboard = DashboardV1Client()
    async with backend_http(app) as http:
        await get_snapshot(http, dashboard)
        for _ in range(3):
            repo.replace(vehicle_13)
        path = f"/api/v1/telemetry/live?stream_id={initial.stream_id}&after={requested_after}"
        async with connect(app, path) as ws:
            await expect_resync(ws, dashboard, initial.stream_id)
        assert (await get_snapshot(http, dashboard))["sequence"] == 15
        async with connect(app, dashboard.cursor.subscription_path) as ws:
            repo.replace(vehicle_13)
            await expect_update(ws, dashboard, 16)


async def test_reconnect_at_oldest_available_cursor(initial, vehicle_13):
    repo = InMemoryVehicleRepository(initial, history_size=2)
    app = create_app(repo)
    dashboard = DashboardV1Client()
    async with backend_http(app) as http:
        await get_snapshot(http, dashboard)
        async with connect(app, dashboard.cursor.subscription_path) as ws:
            repo.replace(vehicle_13)
            await expect_update(ws, dashboard, 13)
            await ws.disconnect()
        repo.replace(vehicle_13)
        repo.replace(vehicle_13)
        async with connect(app, dashboard.cursor.subscription_path) as ws:
            await expect_update(ws, dashboard, 14)
            await expect_update(ws, dashboard, 15)


async def test_concurrent_publications_match_snapshot_and_replay(initial, vehicle_13):
    repo = InMemoryVehicleRepository(initial)
    app = create_app(repo)
    dashboard = DashboardV1Client()
    async with backend_http(app) as http:
        await get_snapshot(http, dashboard)
        published = await asyncio.gather(
            asyncio.to_thread(repo.replace, vehicle_13),
            asyncio.to_thread(repo.replace, vehicle_13.model_copy(update={"position": None})),
        )
        first, second = sorted(published, key=lambda version: version.sequence)
        async with connect(app, dashboard.cursor.subscription_path) as ws:
            for version, sequence in ((first, 13), (second, 14)):
                frame = await expect_update(ws, dashboard, sequence)
                assert frame["vehicle"] == version.vehicles[0].model_dump(mode="json")
        latest = (await http.get("/api/v1/vehicles")).json()
        assert latest == second.model_dump(mode="json")


async def test_slow_client_gets_resync_without_delaying_other_client(initial, vehicle_13):
    repo = InMemoryVehicleRepository(initial, history_size=2)
    app = create_app(repo)
    fast = DashboardV1Client()
    slow = DashboardV1Client()
    blocked = asyncio.Event()
    writable = asyncio.Event()

    async def hold_first_frame(message):
        if message["type"] == "websocket.send" and not blocked.is_set():
            blocked.set()
            await writable.wait()

    async with backend_http(app) as http:
        await get_snapshot(http, fast)
        await get_snapshot(http, slow)
        async with (
            connect(app, fast.cursor.subscription_path) as fast_ws,
            connect(app, slow.cursor.subscription_path, before_send=hold_first_frame) as slow_ws,
        ):
            repo.replace(vehicle_13)
            await blocked.wait()
            await expect_update(fast_ws, fast, 13)
            for sequence in (14, 15, 16):
                repo.replace(vehicle_13)
                await expect_update(fast_ws, fast, sequence)
            writable.set()
            await expect_update(slow_ws, slow, 13)
            await expect_resync(slow_ws, slow, initial.stream_id)
            repo.replace(vehicle_13)
            await expect_update(fast_ws, fast, 17)


@pytest.mark.parametrize("cancel", (False, True))
async def test_idle_socket_releases_its_waiter(initial, cancel):
    registered = asyncio.Event()

    class ObservedRepository(InMemoryVehicleRepository):
        async def next_message(self, stream_id, after):
            registered.set()
            return await super().next_message(stream_id, after)

    repo = ObservedRepository(initial)
    app = create_app(repo)
    dashboard = DashboardV1Client()
    async with backend_http(app) as http:
        await get_snapshot(http, dashboard)
        async with connect(app, dashboard.cursor.subscription_path) as ws:
            await registered.wait()
            assert len(repo._waiters) == 1
            if cancel:
                ws.task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await ws.task
            else:
                await ws.disconnect()
            assert not repo._waiters


@pytest.mark.parametrize("disconnect", (False, True))
async def test_blocked_send_is_cleaned_up(initial, vehicle_13, monkeypatch, disconnect):
    repo = InMemoryVehicleRepository(initial)
    app = create_app(repo)
    dashboard = DashboardV1Client()
    blocked = asyncio.Event()
    cancelled = asyncio.Event()

    if not disconnect:
        monkeypatch.setattr(live, "SEND_TIMEOUT_SECONDS", 0)

    async def hold_frame(message):
        if message["type"] == "websocket.send":
            blocked.set()
            try:
                await asyncio.Future()
            finally:
                cancelled.set()

    async with backend_http(app) as http:
        await get_snapshot(http, dashboard)
        async with connect(app, dashboard.cursor.subscription_path, before_send=hold_frame) as ws:
            repo.replace(vehicle_13)
            await blocked.wait()
            if disconnect:
                await ws.disconnect()
            else:
                await ws.closed(code=1013)
            assert cancelled.is_set()
            assert not repo._waiters


async def test_resync_with_blocked_close_releases_connection(initial, monkeypatch):
    repo = InMemoryVehicleRepository(initial)
    app = create_app(repo)
    monkeypatch.setattr(live, "SEND_TIMEOUT_SECONDS", 0)
    close_codes = []

    async def hold_close(message):
        if message["type"] == "websocket.close":
            close_codes.append(message["code"])
            await asyncio.Future()

    async with connect(app, "/api/v1/telemetry/live?stream_id=previous&after=0", before_send=hold_close) as ws:
        assert json.loads(await ws.receive())["type"] == "resync_required"
        await ws.task
        assert close_codes == [1000]
        assert not repo._waiters


@pytest.mark.parametrize("query", ("after=12", "stream_id=x&after=-1", "stream_id=x&after=12.0"))
async def test_invalid_queries_rejected_before_upgrade(initial, query):
    app = create_app(InMemoryVehicleRepository(initial))
    async with asyncio.timeout(5):
        ws = Socket(app, f"/api/v1/telemetry/live?{query}")
        await ws.closed(code=1008)


@pytest.mark.parametrize("frame", ({"text": "{}"}, {"bytes": b"{}"}))
async def test_client_data_closes_read_only_socket(initial, frame):
    repo = InMemoryVehicleRepository(initial)
    async with connect(create_app(repo), f"/api/v1/telemetry/live?stream_id={initial.stream_id}&after=12") as ws:
        ws.incoming.put_nowait({"type": "websocket.receive", **frame})
        await ws.closed(code=1008)
        assert repo.snapshot() == initial
        assert not repo._waiters


@pytest.mark.parametrize("failure,code", ((OSError, 1013), (RuntimeError, 1011)))
async def test_source_error_then_reconnect(initial, vehicle_13, failure, code):
    class FailingOnce(InMemoryVehicleRepository):
        failed = False

        async def next_message(self, stream_id, after):
            if not self.failed:
                self.failed = True
                raise failure("private source details")
            return await super().next_message(stream_id, after)

    repo = FailingOnce(initial)
    app = create_app(repo)
    dashboard = DashboardV1Client()
    async with backend_http(app) as http:
        await get_snapshot(http, dashboard)
        async with connect(app, dashboard.cursor.subscription_path) as ws:
            await ws.closed(code=code)
        dashboard.connection_lost("Учебный источник недоступен")
        playback_now = datetime.fromisoformat(initial.vehicles[0].observed_at)
        assert dashboard.view(playback_now).connection is DashboardConnection.DISCONNECTED
        assert dashboard.view(playback_now).platforms[0].status is DashboardStatus.STALE

        assert (await get_snapshot(http, dashboard))["sequence"] == 12
        async with connect(app, dashboard.cursor.subscription_path) as ws:
            repo.replace(vehicle_13)
            await expect_update(ws, dashboard, 13)


@pytest.mark.parametrize("changes", ({"sequence": 12}, {"sequence": 14}, {"stream_id": "other"}, {"vehicle": None}))
async def test_invalid_repository_frame_is_never_sent(initial, vehicle_13, changes):
    class InvalidSource(InMemoryVehicleRepository):
        async def next_message(self, stream_id, after):
            message = VehicleUpdate(schema_version=1, stream_id=stream_id, sequence=after + 1, vehicle=vehicle_13)
            return message.model_copy(update=changes)

    app = create_app(InvalidSource(initial))
    async with connect(app, f"/api/v1/telemetry/live?stream_id={initial.stream_id}&after=12") as ws:
        await ws.closed(code=1011)


async def test_playback_clock_distinguishes_stale_and_missing_updates(initial, vehicle_13):
    repo = InMemoryVehicleRepository(initial)
    app = create_app(repo)
    dashboard = DashboardV1Client()
    playback_now = datetime.fromisoformat("2026-12-12T12:00:10Z")
    async with backend_http(app) as http:
        await get_snapshot(http, dashboard)
        async with connect(app, dashboard.cursor.subscription_path) as ws:
            repo.replace(vehicle_13)
            old = await expect_update(ws, dashboard, 13)
            assert old["vehicle"]["observed_at"] == vehicle_13.observed_at
            view = dashboard.view(playback_now)
            assert view.connection is DashboardConnection.CONNECTED
            assert view.platforms[0].status is DashboardStatus.STALE
            assert view.platforms[0].reading.battery_percent == vehicle_13.battery_pct
            assert view.platforms[2].status is DashboardStatus.EMPTY

            missing = vehicle_13.model_copy(update=dict.fromkeys((
                "observed_at", "position", "heading_deg", "speed_mps", "battery_pct", "link_pct",
            )))
            repo.replace(missing)
            assert (await expect_update(ws, dashboard, 14))["vehicle"] == missing.model_dump(mode="json")
            assert dashboard.view(playback_now).platforms[0].status is DashboardStatus.EMPTY
