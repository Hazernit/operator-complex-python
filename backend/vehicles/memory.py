"""Атомарный снимок и ограниченная история одной учебной сессии."""

import asyncio
from collections import deque
from threading import Lock
from uuid import uuid4

from .models import ResyncRequired, Vehicle, VehiclesSnapshot, VehicleUpdate


class InMemoryVehicleRepository:
    def __init__(self, initial: VehiclesSnapshot, *, history_size: int = 256) -> None:
        if history_size < 1:
            raise ValueError("Размер истории должен быть положительным")
        self._lock = Lock()
        self._snapshot = VehiclesSnapshot.model_validate(initial)
        self._history: deque[VehicleUpdate] = deque(maxlen=history_size)
        self._waiters: set[asyncio.Future[None]] = set()

    def snapshot(self) -> VehiclesSnapshot:
        with self._lock:
            return self._snapshot

    def replace(self, vehicle: Vehicle) -> VehiclesSnapshot:
        """Внутреннее обновление источника. Возвращает именно опубликованную версию."""
        with self._lock:
            current = self._snapshot
            if not any(item.id == vehicle.id for item in current.vehicles):
                raise ValueError("Изменение состава требует новой учебной сессии")
            # Весь снимок неизменяем. Уже начатое чтение сохранит предыдущую версию
            # даже во время сериализации JSON за пределами блокировки.
            snapshot = VehiclesSnapshot(
                schema_version=1,
                stream_id=current.stream_id,
                sequence=current.sequence + 1,
                vehicles=tuple(vehicle if row.id == vehicle.id else row for row in current.vehicles),
            )
            update = VehicleUpdate(
                schema_version=1, stream_id=snapshot.stream_id, sequence=snapshot.sequence, vehicle=vehicle,
            )
            self._history.append(update)
            self._snapshot = snapshot
            self._notify_waiters()
            return snapshot

    def start_session(self, vehicles: tuple[Vehicle, ...]) -> VehiclesSnapshot:
        """Опубликовать новый состав с новым идентификатором сессии."""
        snapshot = VehiclesSnapshot(schema_version=1, stream_id=uuid4().hex, sequence=0, vehicles=vehicles)
        with self._lock:
            self._history.clear()
            self._snapshot = snapshot
            self._notify_waiters()
        return snapshot

    async def next_message(self, stream_id: str, after: int) -> VehicleUpdate | ResyncRequired:
        loop = asyncio.get_running_loop()
        while True:
            with self._lock:
                current = self._snapshot
                lag = current.sequence - after
                if stream_id != current.stream_id or not 0 <= lag <= len(self._history):
                    return ResyncRequired(schema_version=1, stream_id=current.stream_id)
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


def _wake(waiter: asyncio.Future[None]) -> None:
    if not waiter.done():
        waiter.set_result(None)
