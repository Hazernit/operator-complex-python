"""Граница чтения для REST и источника учебного потока."""

from typing import Protocol, runtime_checkable

from .models import (
    ResyncRequired, ResyncRequiredV2, VehiclesSnapshot, VehiclesSnapshotV2, VehicleUpdate, VehicleUpdateV2,
)


class VehicleRepository(Protocol):
    def snapshot(self) -> VehiclesSnapshot | VehiclesSnapshotV2:
        """Одним чтением получить записи и соответствующий им курсор."""
        ...


@runtime_checkable
class TelemetryRepository(VehicleRepository, Protocol):
    async def next_message(
        self, stream_id: str, after: int,
    ) -> VehicleUpdate | VehicleUpdateV2 | ResyncRequired | ResyncRequiredV2:
        """Прочитать следующее событие или дождаться его публикации."""
        ...
