"""Общий клиент снимков и обновлений Dashboard."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import StrEnum
import json
import re
from urllib.parse import urlencode

from .dashboard_data import DashboardData, DashboardReading, DashboardSnapshot, DashboardView
from .models import PlatformInfo, Point, TEST_DATA_SOURCE


# The wire schema uses the extended form. Keep accepting the compact form for compatibility.
UTC_TIMESTAMP = re.compile(
    r"(?:[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}|[0-9]{8}T[0-9]{6})(?:[.][0-9]+)?Z"
)


@dataclass(frozen=True, slots=True)
class StreamCursor:
    stream_id: str
    sequence: int
    schema_version: int = 1

    @property
    def subscription_path(self) -> str:
        query = urlencode({"stream_id": self.stream_id, "after": self.sequence})
        return f"/api/v{self.schema_version}/telemetry/live?{query}"


class UpdateResult(StrEnum):
    APPLIED = "applied"
    IGNORED = "ignored"
    RESYNC = "resync"
    ERROR = "error"


def _invalid_constant(value: str) -> None:
    raise ValueError(f"{value} недопустимо в JSON")


def _document(raw: str | bytes, expected_version: int) -> dict:
    try:
        payload = json.loads(raw, parse_constant=_invalid_constant)
    except (ValueError, RecursionError) as error:
        raise ValueError("Ожидается корректный JSON") from error
    if not isinstance(payload, dict):
        raise ValueError("Ожидается объект JSON")
    version = payload.get("schema_version")
    if type(version) is not int or version != expected_version:
        raise ValueError(f"Ожидается schema_version {expected_version}")
    return payload


def _text(payload: dict, key: str, *, nonempty: bool = True) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or (nonempty and not value.strip()):
        raise ValueError(f"{key}: ожидается строка")
    # Escaped lone surrogates parse as Python text but cannot form a UTF-8 URL or Qt label.
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(f"{key}: некорректная строка UTF-8") from error
    return value


def _cursor(payload: dict, schema_version: int) -> StreamCursor:
    stream_id = _text(payload, "stream_id")
    sequence = payload.get("sequence")
    if type(sequence) is not int or sequence < 0:
        raise ValueError("sequence: ожидается неотрицательное целое число")
    return StreamCursor(stream_id, sequence, schema_version)


def _observed_at(raw: object) -> datetime | None:
    if raw is None:
        return None
    if isinstance(raw, str) and UTC_TIMESTAMP.fullmatch(raw):
        try:
            timestamp = datetime.fromisoformat(raw)
        except ValueError:
            pass
        else:
            if timestamp.tzinfo is timezone.utc:
                return timestamp
    raise ValueError("observed_at: ожидается время ISO 8601 в UTC (Z) или null")


def _number(raw: object, key: str) -> int | float | None:
    if raw is not None and type(raw) not in (int, float):
        raise ValueError(f"{key}: ожидается число или null")
    return raw


def _position(raw: object) -> Point | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("position: ожидается объект с x_m и y_m или null")
    x = _number(raw.get("x_m"), "position.x_m")
    y = _number(raw.get("y_m"), "position.y_m")
    if x is None or y is None:
        raise ValueError("position: для положения нужны обе координаты")
    return Point(x, y)


def _vehicle(payload: object, sources: tuple[str, ...]) -> tuple[PlatformInfo, DashboardReading]:
    if not isinstance(payload, dict):
        raise ValueError("Ожидается запись учебной платформы")
    platform_id = _text(payload, "id")
    label = _text(payload, "label", nonempty=False)
    source = _text(payload, "source")
    if source not in sources:
        raise ValueError(f"source: допустимые значения {', '.join(sources)}")

    try:
        observed_at = _observed_at(payload["observed_at"])
        position = _position(payload["position"])
        heading = _number(payload["heading_deg"], "heading_deg")
        speed = _number(payload["speed_mps"], "speed_mps")
        battery = _number(payload["battery_pct"], "battery_pct")
        link = _number(payload["link_pct"], "link_pct")
    except KeyError as error:
        raise ValueError(f"В полной записи отсутствует поле {error.args[0]}") from error
    if heading is not None and not 0 <= heading < 360:
        raise ValueError("heading_deg: допустим диапазон от 0 до 360 без верхней границы")
    if speed is not None and speed < 0:
        raise ValueError("speed_mps: скорость должна быть неотрицательной")

    info = PlatformInfo(platform_id, label, "", source=source, capabilities=())
    reading = DashboardReading(platform_id, observed_at, position, heading, speed, battery, link)
    return info, reading


class _DashboardClient:
    """Обрабатывает снимок и поток. Ввод-вывод и часы задаёт вызывающий код."""

    schema_version: int
    sources: tuple[str, ...]

    def __init__(
        self,
        *,
        source_label: str = TEST_DATA_SOURCE,
        stale_after: timedelta = timedelta(seconds=2),
    ) -> None:
        self._data = DashboardData(stale_after=stale_after)
        self._source_label = source_label
        self._cursor: StreamCursor | None = None

    @property
    def cursor(self) -> StreamCursor | None:
        return self._cursor

    def begin_sync(self) -> None:
        self._cursor = None
        self._data.start_loading()

    def connection_lost(self, message: str) -> None:
        self._cursor = None
        self._data.set_disconnected(message)

    def accept_snapshot(self, raw: str | bytes) -> bool:
        try:
            payload = _document(raw, self.schema_version)
            cursor = _cursor(payload, self.schema_version)
            vehicles = payload.get("vehicles")
            if not isinstance(vehicles, list):
                raise ValueError("vehicles: ожидается список платформ")
            records = [_vehicle(vehicle, self.sources) for vehicle in vehicles]
            self._data.accept_snapshot(DashboardSnapshot(
                self._source_label,
                tuple(info for info, _ in records),
                tuple(reading for _, reading in records),
            ))
        except ValueError as error:
            self._fail(error)
            return False
        self._cursor = cursor
        return True

    def receive(self, raw: str | bytes) -> UpdateResult:
        current = self._cursor
        if current is None:
            return UpdateResult.IGNORED
        try:
            payload = _document(raw, self.schema_version)
            message_type = payload.get("type")
            if message_type == "resync_required":
                _text(payload, "stream_id")
                _text(payload, "reason")
                return self._resync("Источник запросил новый снимок")
            if message_type != "vehicle_update":
                raise ValueError("Неизвестный тип сообщения потока")

            incoming = _cursor(payload, self.schema_version)
            info, reading = _vehicle(payload.get("vehicle"), self.sources)
            if incoming.stream_id != current.stream_id:
                return self._resync("Сменилась учебная сессия")
            if incoming.sequence <= current.sequence:
                return UpdateResult.IGNORED
            if incoming.sequence != current.sequence + 1:
                return self._resync("Пропущено обновление учебных данных")
            if not self._data.replace_vehicle(info, reading):
                return self._resync("Изменился состав учебных платформ")
        except ValueError as error:
            self._fail(error)
            return UpdateResult.ERROR

        self._cursor = incoming
        return UpdateResult.APPLIED

    def view(self, playback_now: datetime) -> DashboardView:
        return self._data.view(playback_now)

    def _fail(self, error: ValueError) -> None:
        self._cursor = None
        self._data.set_error(f"Ошибка формата v{self.schema_version}. {error}")

    def _resync(self, message: str) -> UpdateResult:
        self.connection_lost(message)
        return UpdateResult.RESYNC
