"""Транзакционное хранилище локальных учебных записей Dashboard v1."""

import asyncio
import os
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.engine import Connection, Engine, RowMapping, URL, make_url
from sqlalchemy.exc import ArgumentError, OperationalError, TimeoutError as PoolTimeout
from starlette.concurrency import run_in_threadpool

from .models import ResyncRequired, Vehicle, VehiclesSnapshot, VehicleUpdate
from .postgres_schema import events, sessions, state


MAX_SEQUENCE = (1 << 63) - 1  # PostgreSQL bigint
POLL_INTERVAL_SECONDS = 0.25
UNAVAILABLE_ERRORS = (OperationalError, PoolTimeout)


def postgres_url(value: str | URL | None = None) -> URL:
    value = value if value is not None else os.environ.get("OPERATOR_POSTGRES_URL")
    if not value:
        raise ValueError("Укажите URL PostgreSQL в OPERATOR_POSTGRES_URL")
    try:
        url = make_url(value)
    except ArgumentError:
        raise ValueError("Некорректный URL PostgreSQL") from None
    if url.drivername not in ("postgresql", "postgresql+psycopg"):
        raise ValueError("Поддерживается PostgreSQL с драйвером Psycopg 3")
    return url.set(drivername="postgresql+psycopg")


def create_postgres_engine(value: str | URL | None = None) -> Engine:
    return sa.create_engine(
        postgres_url(value),
        connect_args={"options": "-c timezone=UTC", "connect_timeout": 3},
        pool_pre_ping=True,
        pool_timeout=5,
        hide_parameters=True,
    )


def _snapshot(row: RowMapping | None) -> VehiclesSnapshot:
    if row is None:
        raise OSError("Учебная сессия PostgreSQL не инициализирована")
    return VehiclesSnapshot(
        schema_version=1, stream_id=row["stream_id"], sequence=row["sequence"], vehicles=row["vehicles"],
    )


def _update(row: RowMapping) -> VehicleUpdate:
    return VehicleUpdate(
        schema_version=1, stream_id=row["stream_id"], sequence=row["sequence"], vehicle=row["vehicle"],
    )


def _locked_stream(connection: Connection) -> str | None:
    return connection.execute(sa.select(state.c.stream_id).with_for_update()).scalar_one()


def _activate(connection: Connection, snapshot: VehiclesSnapshot) -> None:
    connection.execute(sessions.insert().values(
        stream_id=snapshot.stream_id, sequence=snapshot.sequence,
        vehicles=snapshot.model_dump(mode="json")["vehicles"],
    ))
    connection.execute(state.update().values(stream_id=snapshot.stream_id))


class PostgresVehicleRepository:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def initialize(self, initial: VehiclesSnapshot) -> VehiclesSnapshot:
        """Создать первую сессию в пустой БД или открыть уже активную."""
        with self._engine.begin() as connection:
            stream_id = _locked_stream(connection)
            if stream_id is None:
                initial = VehiclesSnapshot.model_validate(initial)
                _activate(connection, initial)
                return initial
            row = connection.execute(sa.select(sessions).where(sessions.c.stream_id == stream_id)).mappings().one()
            return _snapshot(row)

    def snapshot(self) -> VehiclesSnapshot:
        statement = sa.select(sessions).join_from(state, sessions)
        try:
            with self._engine.connect() as connection:
                return _snapshot(connection.execute(statement).mappings().one_or_none())
        except UNAVAILABLE_ERRORS as error:
            raise OSError("Учебный источник PostgreSQL недоступен") from error

    def start_session(self, vehicles: tuple[Vehicle, ...]) -> VehiclesSnapshot:
        snapshot = VehiclesSnapshot(schema_version=1, stream_id=uuid4().hex, sequence=0, vehicles=vehicles)
        with self._engine.begin() as connection:
            _locked_stream(connection)
            _activate(connection, snapshot)
        return snapshot

    def replace(self, vehicle: Vehicle) -> VehiclesSnapshot:
        vehicle = Vehicle.model_validate(vehicle)
        with self._engine.begin() as connection:
            stream_id = _locked_stream(connection)
            row = connection.execute(
                sa.select(sessions).where(sessions.c.stream_id == stream_id),
            ).mappings().one_or_none()
            current = _snapshot(row)
            if not any(item.id == vehicle.id for item in current.vehicles):
                raise ValueError("Изменение состава требует новой учебной сессии")
            snapshot = VehiclesSnapshot(
                schema_version=1, stream_id=current.stream_id, sequence=current.sequence + 1,
                vehicles=tuple(vehicle if item.id == vehicle.id else item for item in current.vehicles),
            )
            connection.execute(events.insert().values(
                stream_id=snapshot.stream_id, sequence=snapshot.sequence, vehicle=vehicle.model_dump(mode="json"),
            ))
            connection.execute(sessions.update().where(sessions.c.stream_id == snapshot.stream_id).values(
                sequence=snapshot.sequence, vehicles=snapshot.model_dump(mode="json")["vehicles"],
            ))
        return snapshot

    def history(self, stream_id: str, *, after: int = 0, limit: int = 256) -> tuple[VehicleUpdate, ...]:
        """Прочитать страницу событий активной или завершённой сессии."""
        if after < 0 or limit < 1:
            raise ValueError("Курсор должен быть неотрицательным, размер страницы — положительным")
        if after >= MAX_SEQUENCE:
            return ()
        statement = (
            sa.select(events).where(events.c.stream_id == stream_id, events.c.sequence > after)
            .order_by(events.c.sequence).limit(limit)
        )
        with self._engine.connect() as connection:
            return tuple(_update(row) for row in connection.execute(statement).mappings())

    async def next_message(self, stream_id: str, after: int) -> VehicleUpdate | ResyncRequired:
        while True:
            try:
                message = await run_in_threadpool(self._read_next, stream_id, after)
            except UNAVAILABLE_ERRORS as error:
                raise TimeoutError("Учебный источник PostgreSQL недоступен") from error
            if message is not None:
                return message
            await asyncio.sleep(POLL_INTERVAL_SECONDS)

    def _read_next(self, stream_id: str, after: int) -> VehicleUpdate | ResyncRequired | None:
        event_sequence = events.c.sequence == after + 1 if 0 <= after < MAX_SEQUENCE else sa.false()
        active = state.join(sessions).outerjoin(events, (events.c.stream_id == state.c.stream_id) & event_sequence)
        statement = sa.select(sessions.c.stream_id, sessions.c.sequence, events.c.vehicle).select_from(active)
        with self._engine.connect() as connection:
            row = connection.execute(statement).mappings().one_or_none()
        if row is None:
            raise TimeoutError("Учебная сессия PostgreSQL не инициализирована")
        if stream_id == row["stream_id"]:
            if after == row["sequence"]:
                return None
            if 0 <= after < row["sequence"] and row["vehicle"] is not None:
                return VehicleUpdate(schema_version=1, stream_id=stream_id, sequence=after + 1, vehicle=row["vehicle"])
        return ResyncRequired(schema_version=1, stream_id=row["stream_id"])
