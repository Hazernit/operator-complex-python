"""Нормализованные данные dashboard и источник локальных учебных фикстур."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import StrEnum
import math
from typing import Protocol

from .models import PlatformInfo, Point, TEST_DATA_SOURCE


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Для времени измерения нужен часовой пояс")
    return value.astimezone(timezone.utc)


def _require_finite(name: str, value: float) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name}: требуется число")
    try:
        finite = math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise ValueError(f"{name}: требуется конечное число")


@dataclass(frozen=True, slots=True)
class DashboardReading:
    """Одно наблюдение платформы. None обозначает отсутствующее показание."""

    platform_id: str
    observed_at: datetime | None
    position: Point | None = None
    heading_deg: float | None = None
    speed_mps: float | None = None
    battery_percent: float | None = None
    link_quality_percent: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.platform_id, str) or not self.platform_id.strip():
            raise ValueError("Требуется идентификатор платформы")
        if self.observed_at is not None:
            object.__setattr__(self, "observed_at", _utc(self.observed_at))
        if self.position is not None:
            if not isinstance(self.position, Point):
                raise ValueError("Для position нужны локальные координаты Point")
            _require_finite("position.x", self.position.x)
            _require_finite("position.y", self.position.y)
        for name in ("heading_deg", "speed_mps", "battery_percent", "link_quality_percent"):
            value = getattr(self, name)
            if value is not None:
                _require_finite(name, value)
        for name in ("battery_percent", "link_quality_percent"):
            value = getattr(self, name)
            if value is not None and not 0 <= value <= 100:
                raise ValueError(f"{name}: допустим диапазон от 0 до 100")

    @property
    def has_values(self) -> bool:
        return any(value is not None for value in (
            self.position, self.heading_deg, self.speed_mps,
            self.battery_percent, self.link_quality_percent,
        ))


@dataclass(frozen=True, slots=True)
class DashboardSnapshot:
    source_label: str
    platforms: tuple[PlatformInfo, ...]
    readings: tuple[DashboardReading, ...] = ()


class DashboardSource(Protocol):
    """Источник начального снимка и последующих наблюдений в одинаковых типах."""

    def initial_snapshot(self) -> DashboardSnapshot: ...

    def updates(self) -> Iterator[DashboardReading]: ...


class FixtureDashboardSource:
    """Воспроизводимая последовательность явно помеченных тестовых данных."""

    def __init__(
        self,
        platforms: tuple[PlatformInfo, ...],
        readings: tuple[DashboardReading, ...] = (),
        updates: tuple[DashboardReading, ...] = (),
    ) -> None:
        self._snapshot = DashboardSnapshot(
            f"{TEST_DATA_SOURCE} · локальные фикстуры", tuple(platforms), tuple(readings),
        )
        self._updates = tuple(updates)

    def initial_snapshot(self) -> DashboardSnapshot:
        return self._snapshot

    def updates(self) -> Iterator[DashboardReading]:
        return iter(self._updates)


class DashboardStatus(StrEnum):
    LOADING = "loading"
    EMPTY = "empty"
    READY = "ready"
    STALE = "stale"
    DISCONNECTED = "disconnected"
    ERROR = "error"


class DashboardConnection(StrEnum):
    LOADING = "loading"
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class DashboardPlatformView:
    platform: PlatformInfo
    status: DashboardStatus
    reading: DashboardReading | None = None


@dataclass(frozen=True, slots=True)
class DashboardView:
    source_label: str | None
    status: DashboardStatus
    platforms: tuple[DashboardPlatformView, ...]
    error: str | None
    connection: DashboardConnection


class DashboardData:
    """Применяет снимки и обновления в потоке владельца, без Qt и ввода-вывода."""

    def __init__(self, *, stale_after: timedelta = timedelta(seconds=2)) -> None:
        if stale_after <= timedelta():
            raise ValueError("Порог устаревания должен быть положительным")
        self._stale_after = stale_after
        self._platforms: dict[str, PlatformInfo] = {}
        self._readings: dict[str, DashboardReading] = {}
        self._source_label: str | None = None
        self.start_loading()

    def start_loading(self) -> None:
        self._connection = DashboardConnection.LOADING
        self._error: str | None = None

    def accept_snapshot(self, snapshot: DashboardSnapshot) -> None:
        platforms = {platform.id: platform for platform in snapshot.platforms}
        if len(platforms) != len(snapshot.platforms):
            raise ValueError("Снимок содержит повторяющиеся платформы")
        readings: dict[str, DashboardReading] = {}
        for reading in snapshot.readings:
            if reading.platform_id not in platforms:
                raise ValueError(f"В снимке отсутствует платформа {reading.platform_id}")
            if reading.platform_id in readings:
                raise ValueError(f"Повторное показание платформы {reading.platform_id} в снимке")
            readings[reading.platform_id] = reading
        self._platforms = platforms
        self._readings = readings
        self._source_label = snapshot.source_label
        self._connection = DashboardConnection.CONNECTED
        self._error = None

    def apply_reading(self, reading: DashboardReading) -> bool:
        if self._connection is not DashboardConnection.CONNECTED or reading.platform_id not in self._platforms:
            return False
        previous = self._readings.get(reading.platform_id)
        if previous is not None and previous.observed_at is not None:
            if reading.observed_at is None or reading.observed_at <= previous.observed_at:
                return False
        self._readings[reading.platform_id] = reading
        return True

    def replace_vehicle(self, info: PlatformInfo, reading: DashboardReading) -> bool:
        """Применяет полную запись после проверки последовательности потока."""
        if self._connection is not DashboardConnection.CONNECTED or info.id not in self._platforms:
            return False
        if reading.platform_id != info.id:
            raise ValueError("Идентификаторы платформы и показания должны совпадать")
        self._platforms[info.id] = info
        self._readings[info.id] = reading
        return True

    def set_disconnected(self, message: str) -> None:
        self._connection = DashboardConnection.DISCONNECTED
        self._error = message

    def set_error(self, message: str) -> None:
        self._connection = DashboardConnection.ERROR
        self._error = message

    def view(self, now: datetime | None = None) -> DashboardView:
        now = datetime.now(timezone.utc) if now is None else _utc(now)
        platforms = tuple(self._platform_view(platform, now) for platform in self._platforms.values())
        if self._connection is DashboardConnection.CONNECTED:
            statuses = {platform.status for platform in platforms}
            if DashboardStatus.READY in statuses:
                status = DashboardStatus.READY
            elif DashboardStatus.STALE in statuses:
                status = DashboardStatus.STALE
            else:
                status = DashboardStatus.EMPTY
        else:
            status = DashboardStatus(self._connection.value)
        return DashboardView(self._source_label, status, platforms, self._error, self._connection)

    def _platform_view(self, platform: PlatformInfo, now: datetime) -> DashboardPlatformView:
        reading = self._readings.get(platform.id)
        if reading is None or not reading.has_values:
            return DashboardPlatformView(platform, DashboardStatus.EMPTY)
        status = DashboardStatus.STALE
        if self._connection is DashboardConnection.CONNECTED and reading.observed_at is not None:
            age = now - reading.observed_at
            if timedelta() <= age <= self._stale_after:
                status = DashboardStatus.READY
        return DashboardPlatformView(platform, status, reading)
