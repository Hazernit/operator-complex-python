"""Прикладная операция чтения, независимая от транспорта и реализации хранилища."""

from pydantic import ValidationError

from .models import VehiclesSnapshot, VehiclesSnapshotV2
from .repository import VehicleRepository


class InvalidSnapshot(Exception):
    """Источник нарушил контракт выбранной версии Dashboard."""


class SourceUnavailable(Exception):
    """Не удалось прочитать локальный источник."""


class VehicleService:
    def __init__(
        self, repository: VehicleRepository, snapshot_model: type[VehiclesSnapshot | VehiclesSnapshotV2],
    ) -> None:
        self._repository = repository
        self._snapshot_model = snapshot_model

    def get_snapshot(self) -> VehiclesSnapshot | VehiclesSnapshotV2:
        try:
            return self._snapshot_model.model_validate(self._repository.snapshot())
        except ValidationError as error:
            raise InvalidSnapshot from error
        except OSError as error:
            raise SourceUnavailable from error
