"""Read a single local harbor journal. Never follow paths or commands from the file."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import stat

from .fleet_session import MAX_LINE, NUMERIC, Stream

MAX_BYTES = 32 * 1024 * 1024
MAX_EVENTS = 120_000


@dataclass(frozen=True, slots=True)
class Sample:
    status: str
    observed: float | None
    xyz: tuple[float, float, float] | None
    speed: float | None
    value: float | None
    distance: float


@dataclass(frozen=True, slots=True)
class Lesson:
    names: dict[str, str]
    transport: str
    times: tuple[float, ...]
    tracks: dict[str, tuple[Sample, ...]]
    pauses: int
    declared: int | None
    partial: int
    declared_partial: int | None
    stop: str
    truncated: bool
    digest: str

    @property
    def complete(self):
        return (not self.truncated and self.declared == len(self.times)
                and self.declared_partial == self.partial)

    @property
    def summary(self):
        actual = len(self.times)
        expected = str(self.declared) if self.declared is not None else "нет данных"
        if self.truncated:
            status = "Запись прервана, последняя строка оборвана"
        elif not self.stop:
            status = "Запись прервана, нет события остановки"
        elif not self.complete:
            status = "Неполная запись, проверьте число кадров"
        elif self.stop in ("stop", "window_closed"):
            status = "Запись завершена"
        else:
            status = "Запись прервана"
        reason = {"error": "ошибка занятия", "eof": "канал закрыт", "signal": "внешний сигнал",
                  "window_closed": "окно закрыто"}.get(self.stop)
        if reason:
            status += f" ({reason})"
        gaps = f"С пропусками {self.partial}"
        if self.declared_partial != self.partial:
            count = self.declared_partial if self.declared_partial is not None else "нет данных"
            gaps += f", заявлено {count}"
        return f"{status}  ·  Прочитано кадров {actual}, заявлено {expected}  ·  {gaps}  ·  Пауз {self.pauses}"


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Повтор поля JSON")
        result[key] = value
    return result


def _reject_constant(_):
    raise ValueError("Неконечное число в записи")


def _safe_name(value):
    return (isinstance(value, str) and 1 <= len(value) <= 48 and value == value.strip()
            and all(c.isalnum() or c in " ._-()«»" for c in value))


def read_lesson(path: Path) -> Lesson:
    """Bounded, atomic import. Even a failed session may contain usable frames."""
    if path.suffix.lower() != ".jsonl" or not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("Выберите обычный файл занятия .jsonl без символической ссылки.")
    flags = getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    with open(path, "rb", opener=lambda p, f: os.open(p, f | flags)) as src:
        info = os.fstat(src.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
            raise ValueError("Нужен файл JSONL размером не более 32 МиБ.")
        return _parse(src)


def _parse(src):
    stream = Stream()
    tracks, names, times = {}, {}, []
    total = pauses = 0
    digest = hashlib.sha256()
    declared = declared_partial = None
    stop = transport = ""
    failed = truncated = False
    for number in range(1, MAX_EVENTS + 2):
        line = src.readline(MAX_LINE + 1)
        if not line:
            break
        total += len(line)
        if number > MAX_EVENTS or total > MAX_BYTES or len(line) > MAX_LINE:
            raise ValueError("Превышен предел журнала или строки. До 32 МиБ, 120 000 строк и 64 КиБ на строку.")
        digest.update(line)
        try:
            event = json.loads(line.decode("utf-8-sig" if number == 1 else "utf-8"),
                               object_pairs_hook=_unique, parse_constant=_reject_constant)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            if (times and not stream.ended and not line.endswith(b"\n")
                    and line.lstrip().startswith(b"{") and not line.rstrip().endswith(b"}")):
                truncated = True
                break
            raise ValueError(f"Строка {number}. Проверьте JSON и кодировку UTF-8.") from exc
        except (RecursionError, ValueError) as exc:
            raise ValueError(f"Строка {number}. Повреждённая структура JSON.") from exc
        if not isinstance(event, dict) or stream.ended:
            raise ValueError(f"Строка {number}. Нужна запись одного занятия.")
        kind = event.get("type")
        if failed and kind != "stopped":
            raise ValueError(f"Строка {number}. Неожиданное событие после ошибки.")
        if kind == "error":
            if not stream.session or event.get("session_id") != stream.session:
                raise ValueError(f"Строка {number}. Неверный идентификатор занятия.")
            failed = True
            continue
        try:
            # Live sessions require exact final counters. Replay also accepts a
            # damaged summary, comparing both original counts with actual data below.
            if kind == "stopped":
                stream.accept({k: v for k, v in event.items() if k not in ("frames", "partial_frames")})
            else:
                stream.accept(event)
        except (ValueError, KeyError, TypeError, OverflowError) as exc:
            raise ValueError(f"Строка {number}. Проверьте версию, порядок кадров, время и показания.") from exc
        if kind == "starting":
            transport = event.get("transport")
            if transport not in ("ros2", "gazebo"):
                raise ValueError("Неизвестный формат или источник занятия.")
            for model in event["models"]:
                if not _safe_name(model.get("name")):
                    raise ValueError("Некорректное имя учебной модели.")
                names[model["id"]] = model["name"]
                tracks[model["id"]] = []
        elif kind == "frame":
            times.append(event["sim_time_s"])
            for v in event["vehicles"]:
                track = tracks[v["id"]]
                status = v.get("status", "valid")
                previous = track[-1] if track else None
                xyz = tuple(v[k] for k in NUMERIC[:3]) if status == "valid" else None
                distance = previous.distance if previous else 0.0
                if xyz is not None and previous and previous.xyz is not None:
                    distance += math.dist(xyz, previous.xyz)
                track.append(Sample(status, v.get("observed_at_s", times[-1]), xyz,
                                    v["speed_mps"], v["value"], distance))
        elif kind == "paused":
            pauses += 1
        elif kind == "stopped":
            declared = event.get("frames")
            declared_partial = event.get("partial_frames", None if stream.partial_policy else 0)
            for count in (declared, declared_partial):
                if count is not None and (type(count) is not int or not 0 <= count < 2**53):
                    raise ValueError("Повреждён итоговый счётчик кадров.")
            stop = "error" if failed else event.get("reason", "unknown")
            if not isinstance(stop, str):
                raise ValueError("Повреждена причина остановки.")
    if not times:
        raise ValueError("В журнале нет ни одного читаемого кадра занятия.")
    return Lesson(names, transport, tuple(times), {k: tuple(v) for k, v in tracks.items()},
                  pauses, declared, stream.partial_frames, declared_partial, stop, truncated, digest.hexdigest())
