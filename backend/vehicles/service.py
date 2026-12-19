"""Прикладная операция чтения, независимая от транспорта и реализации хранилища."""

from pydantic import ValidationError

from .models import VehiclesSnapshot
from .repository import VehicleRepository


class InvalidSnapshot(Exception):
    """Источник нарушил контракт Dashboard v1."""


class SourceUnavailable(Exception):
    """Не удалось прочитать локальный источник."""


class VehicleService:
    def __init__(self, repository: VehicleRepository) -> None:
        self._repository = repository

    def get_snapshot(self) -> VehiclesSnapshot:
        try:
            return VehiclesSnapshot.model_validate(self._repository.snapshot())
        except ValidationError as error:
            raise InvalidSnapshot from error
        except OSError as error:
            raise SourceUnavailable from error
