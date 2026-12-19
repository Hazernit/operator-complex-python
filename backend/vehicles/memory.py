"""Одна учебная сессия с фиксированным составом объектов."""

from threading import Lock

from .models import Vehicle, VehiclesSnapshot


class InMemoryVehicleRepository:
    def __init__(self, initial: VehiclesSnapshot) -> None:
        self._lock = Lock()
        self._snapshot = VehiclesSnapshot.model_validate(initial)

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
            self._snapshot = VehiclesSnapshot(
                schema_version=1,
                stream_id=current.stream_id,
                sequence=current.sequence + 1,
                vehicles=tuple(vehicle if row.id == vehicle.id else row for row in current.vehicles),
            )
            return self._snapshot
