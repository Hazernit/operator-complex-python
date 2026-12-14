"""Граница чтения для REST и источника учебного потока."""

from typing import Protocol

from .models import VehiclesSnapshot


class VehicleRepository(Protocol):
    def snapshot(self) -> VehiclesSnapshot:
        """Одним чтением получить записи и соответствующий им курсор."""
        ...
