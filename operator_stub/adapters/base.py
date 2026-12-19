"""Граница между общим приложением и сменным источником данных.

Реальный адаптер в будущем преобразует согласованные сообщения оборудования
в AdapterSnapshot. Сам интерфейс не устанавливает сетевые соединения и не
обещает поддержку неизвестного оборудования.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, TYPE_CHECKING

from operator_stub.models import PlatformInfo, Pose, TelemetryField

if TYPE_CHECKING:
    from operator_stub.sensor_data import SensorFrame


@dataclass
class AdapterSnapshot:
    pose: Pose
    speed: float
    values: dict[str, Any]
    sensor_frame: SensorFrame | None = None
    true_pose: Pose | None = None
    yaw_rate_deg_s: float = 0.0
    collision: bool = False
    altitude: float = 0.0
    flight_state: str | None = None
    failsafe: str | None = None


class RobotAdapter(ABC):
    info: PlatformInfo
    initial_pose: Pose
    field_specs: dict[str, TelemetryField]

    @abstractmethod
    def connect(self) -> AdapterSnapshot:
        """Подключиться и вернуть подтверждённое начальное состояние."""

    @abstractmethod
    def disconnect(self) -> None:
        """Прекратить сеанс и сбросить отложенные команды."""

    @abstractmethod
    def set_velocity(self, forward: float, turn: float) -> None:
        """Задать нормированный демонстрационный ввод, диапазон [-1; 1]."""

    def halt(self) -> None:
        """Немедленная остановка учебной среды; реальный адаптер определит свой STOP."""
        self.set_velocity(0.0, 0.0)

    def takeoff(self, altitude: float) -> None:
        """Взлететь и удерживать высоту в метрах; только для воздушных платформ."""
        raise ValueError("Адаптер платформы не поддерживает полёт")

    def land(self) -> None:
        """Сесть в текущей точке."""
        raise ValueError("Адаптер платформы не поддерживает полёт")

    def set_altitude(self, altitude: float) -> None:
        """Сменить высоту удержания в полёте, м."""
        raise ValueError("Адаптер платформы не поддерживает полёт")

    @abstractmethod
    def tick(self, dt: float) -> AdapterSnapshot:
        """Получить следующее состояние, не блокируя поток интерфейса.

        Вызывается и без связи: время аппарата не останавливается, поэтому
        БПЛА в воздухе продолжает бортовой возврат.
        """

    @abstractmethod
    def reset(self) -> AdapterSnapshot:
        """Сбросить только демонстрационную модель."""

