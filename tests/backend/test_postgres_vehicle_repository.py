"""Проверки на PostgreSQL. Каждый тест получает отдельную временную БД."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import os
from pathlib import Path
from uuid import uuid4

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

pytest.importorskip("psycopg")
sa = pytest.importorskip("sqlalchemy")
pytest.importorskip("alembic")

from alembic import command
from alembic.config import Config

from backend.main import create_app
from backend.postgres import create_postgres_app
from backend.vehicles.fixtures import demo_snapshot
from backend.vehicles.models import ResyncRequired, VehiclesSnapshot, VehicleUpdate
from backend.vehicles.postgres import PostgresVehicleRepository, create_postgres_engine
from backend.vehicles.postgres_schema import events
from operator_stub.dashboard_v1 import DashboardV1Client, UpdateResult


CONFIG = Path(__file__).resolve().parents[2] / "backend/alembic.ini"


@pytest.fixture
def test_db(monkeypatch):
    admin_url = os.environ.get("OPERATOR_TEST_POSTGRES_URL")
    if not admin_url:
        pytest.skip("Укажите OPERATOR_TEST_POSTGRES_URL для изолированных тестов PostgreSQL")
    admin = create_postgres_engine(admin_url).execution_options(isolation_level="AUTOCOMMIT")
    name = f"operator_test_{uuid4().hex}"
    url = admin.url.set(database=name)
    monkeypatch.setenv("OPERATOR_POSTGRES_URL", url.render_as_string(hide_password=False))
    try:
        with admin.connect() as connection:
            connection.exec_driver_sql(f'CREATE DATABASE "{name}"')
        try:
            yield url
        finally:
            with admin.connect() as connection:
                connection.exec_driver_sql(f'DROP DATABASE "{name}" WITH (FORCE)')
    finally:
        admin.dispose()


@pytest.fixture
def engine(test_db):
    command.upgrade(Config(CONFIG), "head")
    engine = create_postgres_engine(test_db)
    try:
        yield engine
    finally:
        engine.dispose()


def test_migration_upgrade_downgrade_and_reupgrade(test_db):
    config = Config(CONFIG)
    engine = create_postgres_engine(test_db)
    expected_tables = {"dashboard_sessions", "dashboard_state", "dashboard_events"}
    try:
        assert not sa.inspect(engine).get_table_names()
        command.upgrade(config, "head")
        assert expected_tables <= set(sa.inspect(engine).get_table_names())
        command.check(config)
        repository = PostgresVehicleRepository(engine)
        initial = repository.initialize(demo_snapshot())
        repository.replace(initial.vehicles[0])
        command.downgrade(config, "base")
        assert expected_tables.isdisjoint(sa.inspect(engine).get_table_names())
        command.upgrade(config, "head")
        assert repository.history(initial.stream_id) == ()
        with pytest.raises(OSError, match="не инициализирована"):
            repository.snapshot()
        assert repository.initialize(initial) == initial
    finally:
        engine.dispose()


def test_keeps_history_and_missing_values_after_reopening_and_rotating_session(engine):
    repository = PostgresVehicleRepository(engine)
    initial = repository.initialize(demo_snapshot())
    observation = initial.vehicles[0].model_copy(update={
        "observed_at": "2026-12-12T12:00:02.1234567Z", "battery_pct": 0, "link_pct": None,
    })
    repository.replace(observation)
    missing = initial.vehicles[2]
    expected = repository.replace(missing)
    engine.dispose()

    reopened = PostgresVehicleRepository(engine)
    assert reopened.initialize(demo_snapshot()) == expected
    assert reopened.snapshot() == expected
    first, second = reopened.history(initial.stream_id)
    assert (first.sequence, first.vehicle) == (1, observation)
    assert (second.sequence, second.vehicle) == (2, missing)
    assert reopened.history(initial.stream_id, after=1, limit=1) == (second,)
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SHOW TIME ZONE").scalar_one() == "UTC"
        timestamps = connection.execute(sa.select(events.c.recorded_at)).scalars()
        assert all(timestamp.utcoffset() == timedelta() for timestamp in timestamps)

    empty = reopened.start_session(())
    assert empty.vehicles == ()
    assert reopened.snapshot() == empty
    assert reopened.history(initial.stream_id) == (first, second)
    assert reopened.history("missing-stream") == ()
    assert asyncio.run(reopened.next_message(initial.stream_id, 2)) == ResyncRequired(
        schema_version=1, stream_id=empty.stream_id,
    )


def test_updates_rollback_both_history_and_snapshot(engine):
    repository = PostgresVehicleRepository(engine)
    initial = repository.initialize(demo_snapshot())
    observation = initial.vehicles[0]
    with pytest.raises(ValueError, match="новой учебной сессии"):
        repository.replace(observation.model_copy(update={"id": "missing-id"}))
    with engine.begin() as connection:
        connection.exec_driver_sql("ALTER TABLE dashboard_sessions ADD CONSTRAINT force_rollback CHECK (sequence = 0)")
    with pytest.raises(sa.exc.IntegrityError):
        repository.replace(observation)
    assert repository.snapshot() == initial
    assert repository.history(initial.stream_id) == ()
    with engine.begin() as connection:
        connection.exec_driver_sql("ALTER TABLE dashboard_sessions DROP CONSTRAINT force_rollback")
    assert repository.replace(observation).sequence == 1


def test_concurrent_initialization_and_publications_keep_a_contiguous_history(engine):
    repository = PostgresVehicleRepository(engine)
    with ThreadPoolExecutor(max_workers=4) as threads:
        initialized = list(threads.map(repository.initialize, (demo_snapshot() for _ in range(4))))
        initial = initialized[0]
        assert initialized == [initial] * 4
        observations = [initial.vehicles[0].model_copy(update={"battery_pct": i}) for i in range(8)]
        published = list(threads.map(repository.replace, observations))
    history = repository.history(initial.stream_id)
    assert [event.sequence for event in history] == list(range(1, 9))
    assert [event.vehicle for event in history] == [item.vehicles[0] for item in sorted(published, key=lambda x: x.sequence)]
    assert repository.snapshot().vehicles[0] == history[-1].vehicle


def test_restart_replays_events_on_websocket_and_recovers_database_connection(engine, test_db):
    writer = PostgresVehicleRepository(engine)
    client = DashboardV1Client()
    with TestClient(create_postgres_app()) as http:
        assert client.accept_snapshot(http.get("/api/v1/vehicles").content)
        cursor = client.cursor
        initial = writer.snapshot()
        with http.websocket_connect(cursor.subscription_path) as socket:
            writer.replace(initial.vehicles[0])
            assert client.receive(socket.receive_text()) is UpdateResult.APPLIED
        cursor = client.cursor

    with engine.connect() as connection:
        pid = connection.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
    separate_engine = create_postgres_engine(test_db)
    try:
        with separate_engine.connect() as connection:
            assert connection.execute(sa.text("SELECT pg_terminate_backend(:pid, 5000)"), {"pid": pid}).scalar_one()
    finally:
        separate_engine.dispose()
    replayed = writer.replace(initial.vehicles[2])

    with TestClient(create_postgres_app()) as http:
        expected = http.get("/api/v1/vehicles")
        assert expected.status_code == 200
        assert VehiclesSnapshot.model_validate_json(expected.content) == replayed
        with http.websocket_connect(cursor.subscription_path) as socket:
            assert client.receive(socket.receive_text()) is UpdateResult.APPLIED
            assert client.cursor.sequence == replayed.sequence
            fresh = writer.replace(initial.vehicles[1])
            assert VehicleUpdate.model_validate_json(socket.receive_text()).sequence == fresh.sequence
            empty = writer.start_session(())
            assert ResyncRequired.model_validate_json(socket.receive_text()).stream_id == empty.stream_id
            with pytest.raises(WebSocketDisconnect) as closed:
                socket.receive_text()
            assert closed.value.code == 1000
        assert http.get("/api/v1/vehicles").json()["vehicles"] == []


def test_unavailable_database_returns_http_and_websocket_errors(test_db):
    engine = create_postgres_engine(test_db.set(database=f"missing_{uuid4().hex}"))
    try:
        with TestClient(create_app(PostgresVehicleRepository(engine))) as http:
            response = http.get("/api/v1/vehicles")
            assert response.status_code == 503
            assert response.json() == {"detail": "Учебный источник недоступен"}
            with http.websocket_connect("/api/v1/telemetry/live?stream_id=offline&after=0") as socket:
                with pytest.raises(WebSocketDisconnect) as closed:
                    socket.receive_text()
                assert closed.value.code == 1013
    finally:
        engine.dispose()
