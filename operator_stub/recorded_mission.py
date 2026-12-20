"""Bind a static demo route to the offline playback of one Dashboard v1 lesson."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
import json

from .dashboard_v1 import DashboardV1Client, UpdateResult
from .models import Point
from .recorded_playback import PlaybackEvent, PlaybackState
from .world import HEIGHT, WIDTH


MAX_ROUTE_POINTS = 500


@dataclass(frozen=True, slots=True)
class MissionDraft:
    """An ordered plan. Its points do not imply any observed waypoint progress."""

    platform_id: str | None = None
    points: tuple[Point, ...] = ()

    def __post_init__(self) -> None:
        if self.platform_id is not None:
            if not isinstance(self.platform_id, str) or not self.platform_id.strip():
                raise ValueError("Укажите идентификатор учебной платформы")
            self.platform_id.encode("utf-8")
        if not isinstance(self.points, tuple) or len(self.points) > MAX_ROUTE_POINTS:
            raise ValueError(f"Ожидается кортеж до {MAX_ROUTE_POINTS} точек")
        for point in self.points:
            if (not isinstance(point, Point)
                    or type(point.x) not in (int, float) or type(point.y) not in (int, float)
                    or not 0 <= point.x <= WIDTH or not 0 <= point.y <= HEIGHT):
                raise ValueError("Точка должна находиться внутри учебного поля Desktop")

    @classmethod
    def from_route_v1(cls, route: dict) -> MissionDraft:
        if (not isinstance(route, dict) or route.get("format") != "operator-stub-route"
                or type(route.get("version")) is not int or route["version"] != 1
                or route.get("coordinate_system") != "demo-local"):
            raise ValueError("Ожидается маршрут operator-stub-route v1 в координатах demo-local")
        points = route.get("points")
        if not isinstance(points, list) or len(points) > MAX_ROUTE_POINTS:
            raise ValueError(f"Ожидается список до {MAX_ROUTE_POINTS} точек")
        if any(not isinstance(point, dict) or not {"x", "y"} <= point.keys() for point in points):
            raise ValueError("У каждой точки должны быть координаты x и y")
        return cls(route.get("platform_id"), tuple(Point(p["x"], p["y"]) for p in points))

    def to_route_v1(self) -> dict:
        result = {
            "format": "operator-stub-route", "version": 1, "coordinate_system": "demo-local",
            "points": [{"x": point.x, "y": point.y} for point in self.points],
        }
        if self.platform_id is not None:
            result["platform_id"] = self.platform_id
        return result

    def prepare(self, recording: dict) -> RecordedMission:
        """Validate the entire stream before opening a READY cursor."""
        if self.platform_id is None or not self.points:
            raise ValueError("Для просмотра выберите платформу и задайте хотя бы одну точку")
        if not isinstance(recording, dict) or not isinstance(recording.get("updates"), list):
            raise ValueError("Ожидается учебная запись со снимком и списком обновлений")
        snapshot = recording.get("snapshot")
        client = DashboardV1Client()
        if (not isinstance(snapshot, dict) or not isinstance(snapshot.get("vehicles"), list)
                or not client.accept_snapshot(_encode(snapshot))):
            raise ValueError("Некорректный начальный снимок Dashboard v1")
        vehicles = {v["id"]: v for v in snapshot["vehicles"]}
        if self.platform_id not in vehicles:
            raise ValueError("Выбранной платформы нет в начальном снимке")
        # A step always consumes one global sequence, even for a different platform.
        first = snapshot["sequence"]
        observations = [_encode(vehicles[self.platform_id])]
        accepted_updates: dict[int, str] = {}
        for update in recording["updates"]:
            encoded = _encode(update)
            result = client.receive(encoded)
            if result == UpdateResult.IGNORED:
                # The live client drops old updates. A self-contained recording
                # also has a known lower bound and a fixed platform inventory.
                sequence = update["sequence"]
                if sequence < first or update["vehicle"]["id"] not in vehicles:
                    raise ValueError("Повтор вне границ записи или для неизвестной платформы")
                # The initial snapshot does not contain a primary vehicle_update.
                previous = accepted_updates.get(sequence)
                if previous is not None and not _same_update(previous, encoded):
                    raise ValueError(f"Конфликт повторного обновления Dashboard v1, sequence={sequence}")
                continue
            if result != UpdateResult.APPLIED:
                raise ValueError("Нарушена последовательность или формат обновлений Dashboard v1")
            accepted_updates[update["sequence"]] = encoded
            vehicle = update["vehicle"]
            observations.append(_encode(vehicle) if vehicle["id"] == self.platform_id else observations[-1])
        state = PlaybackState.from_recording(first, first + len(observations) - 1)
        return RecordedMission(self, snapshot["stream_id"], state, tuple(observations))


def _encode(document: object, *, sort_keys: bool = False) -> str:
    try:
        return json.dumps(document, allow_nan=False, sort_keys=sort_keys)
    except (TypeError, ValueError, RecursionError) as error:
        raise ValueError("Ожидаются данные JSON с конечными числами") from error


def _same_update(left: str, right: str) -> bool:
    # Object member order does not change the received JSON document.
    return left == right or _encode(json.loads(left), sort_keys=True) == _encode(json.loads(right), sort_keys=True)


@dataclass(frozen=True, slots=True)
class RecordedMission:
    """A session created by MissionDraft.prepare(). Only stored observations are used."""

    route: MissionDraft
    stream_id: str
    state: PlaybackState
    _observations: tuple[str, ...] = field(repr=False)

    def __post_init__(self) -> None:
        if (not isinstance(self.route, MissionDraft) or self.route.platform_id is None or not self.route.points
                or not isinstance(self.stream_id, str) or not self.stream_id.strip()
                or not isinstance(self.state, PlaybackState) or not isinstance(self._observations, tuple)
                or len(self._observations) != self.state.final_sequence - self.state.first_sequence + 1):
            raise ValueError("Маршрут, поток и границы сеанса должны соответствовать записи")

    @property
    def vehicle(self) -> dict:
        """Return a detached Dashboard v1 vehicle at the current global cursor."""
        return json.loads(self._observations[self.state.sequence - self.state.first_sequence])

    def transition(self, event: PlaybackEvent, *, sequence: int | None = None) -> RecordedMission:
        state = self.state.transition(event, sequence=sequence)
        return self if state is self.state else replace(self, state=state)
