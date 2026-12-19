"""Граница чтения для REST и источника учебного потока."""

from typing import Protocol, runtime_checkable

from .models import ResyncRequired, VehiclesSnapshot, VehicleUpdate


class VehicleRepository(Protocol):
    def snapshot(self) -> VehiclesSnapshot:
        """Одним чтением получить записи и соответствующий им курсор."""
        ...


@runtime_checkable
class TelemetryRepository(VehicleRepository, Protocol):
    async def next_message(self, stream_id: str, after: int) -> VehicleUpdate | ResyncRequired:
        """Прочитать следующее событие или дождаться его публикации."""
        ...
