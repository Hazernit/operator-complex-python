"""Атомарный снимок и ограниченная история одной учебной сессии."""

import asyncio
from collections import deque
from threading import Lock
from typing import Generic, TypeVar
from uuid import uuid4

from .models import (
    ResyncRequired, ResyncRequiredV2, Vehicle, VehicleV2, VehiclesSnapshot, VehiclesSnapshotV2,
    VehicleUpdate, VehicleUpdateV2,
)


SnapshotType = TypeVar("SnapshotType", VehiclesSnapshot, VehiclesSnapshotV2)
UpdateType = TypeVar("UpdateType", VehicleUpdate, VehicleUpdateV2)
ResyncType = TypeVar("ResyncType", ResyncRequired, ResyncRequiredV2)


class _InMemoryRepository(Generic[SnapshotType, UpdateType, ResyncType]):
    _version: int
    _snapshot_model: type[SnapshotType]
    _update_model: type[UpdateType]
    _resync_model: type[ResyncType]

    def __init__(self, initial: SnapshotType, *, history_size: int = 256) -> None:
        if history_size < 1:
            raise ValueError("Размер истории должен быть положительным")
        self._lock = Lock()
        self._snapshot = self._snapshot_model.model_validate(initial)
        self._history: deque[UpdateType] = deque(maxlen=history_size)
        self._waiters: set[asyncio.Future[None]] = set()

    def snapshot(self) -> SnapshotType:
        with self._lock:
            return self._snapshot

    def replace(self, vehicle: Vehicle | VehicleV2) -> SnapshotType:
        """Внутреннее обновление источника. Возвращает именно опубликованную версию."""
        with self._lock:
            current = self._snapshot
            if not any(item.id == vehicle.id for item in current.vehicles):
                raise ValueError("Изменение состава требует новой учебной сессии")
            # Весь снимок неизменяем. Уже начатое чтение сохранит предыдущую версию
            # даже во время сериализации JSON за пределами блокировки.
            snapshot = self._snapshot_model(
                schema_version=self._version,
                stream_id=current.stream_id,
                sequence=current.sequence + 1,
                vehicles=tuple(vehicle if row.id == vehicle.id else row for row in current.vehicles),
            )
            update = self._update_model(
                schema_version=self._version, stream_id=snapshot.stream_id, sequence=snapshot.sequence, vehicle=vehicle,
            )
            self._history.append(update)
            self._snapshot = snapshot
            self._notify_waiters()
            return snapshot

    def start_session(self, vehicles: tuple[Vehicle | VehicleV2, ...]) -> SnapshotType:
        """Опубликовать новый состав с новым идентификатором сессии."""
        snapshot = self._snapshot_model(
            schema_version=self._version, stream_id=uuid4().hex, sequence=0, vehicles=vehicles,
        )
        with self._lock:
            self._history.clear()
            self._snapshot = snapshot
            self._notify_waiters()
        return snapshot

    async def next_message(self, stream_id: str, after: int) -> UpdateType | ResyncType:
        loop = asyncio.get_running_loop()
        while True:
            with self._lock:
                current = self._snapshot
                lag = current.sequence - after
                if stream_id != current.stream_id or not 0 <= lag <= len(self._history):
                    return self._resync_model(schema_version=self._version, stream_id=current.stream_id)
                if lag:
                    return self._history[-lag]
                # The cursor check and registration share the publisher's lock.
                waiter = loop.create_future()
                self._waiters.add(waiter)
            try:
                await waiter
            finally:
                with self._lock:
                    self._waiters.discard(waiter)

    def _notify_waiters(self) -> None:
        # replace() may run in a producer thread. Each waiting socket gets one wakeup.
        for waiter in self._waiters:
            waiter.get_loop().call_soon_threadsafe(_wake, waiter)
        self._waiters.clear()


class InMemoryVehicleRepository(_InMemoryRepository[VehiclesSnapshot, VehicleUpdate, ResyncRequired]):
    _version = 1
    _snapshot_model = VehiclesSnapshot
    _update_model = VehicleUpdate
    _resync_model = ResyncRequired


class InMemoryVehicleRepositoryV2(_InMemoryRepository[VehiclesSnapshotV2, VehicleUpdateV2, ResyncRequiredV2]):
    _version = 2
    _snapshot_model = VehiclesSnapshotV2
    _update_model = VehicleUpdateV2
    _resync_model = ResyncRequiredV2


def _wake(waiter: asyncio.Future[None]) -> None:
    if not waiter.done():
        waiter.set_result(None)
