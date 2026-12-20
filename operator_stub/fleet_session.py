"""Read the local harbor lesson protocol without importing ROS or Gazebo into Qt."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import signal
import sys
import time

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, Signal


TYPES = {"uav": ("БПЛА", "altimeter", "м"), "ugv": ("НРТК", "imu", "°/с"),
         "usv": ("БЭК", "magnetometer", "мкТл")}
MAX_LINE = 64 * 1024
LESSON = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1])) / "simulation/gazebo"


def finite(value):
    return type(value) in (float, int) and -1e9 < value < 1e9 and math.isfinite(value)


class Stream:
    """Reject mixed sessions, stale cursors and incomplete measurements."""

    def __init__(self):
        self.session = None
        self.ids = set()
        self.sequence = 0
        self.last_time = -1
        self.ready = self.ended = False

    def accept(self, event):
        if not isinstance(event, dict) or self.ended:
            raise ValueError("Нарушена структура событий занятия")
        kind = event.get("type")
        if kind == "error":
            raise ValueError(str(event.get("message", "Ошибка симулятора"))[:400])
        session = event.get("session_id")
        if not self.session:
            models = event.get("models")
            if (kind != "starting" or not isinstance(session, str) or not session
                    or event.get("schema_version") != 1 or event.get("source") != "simulation"
                    or not isinstance(models, list) or not 1 <= len(models) <= 3):
                raise ValueError("Не получено описание учебной сцены")
            ids = {m["id"] for m in models}
            if len(ids) != len(models) or not ids <= TYPES.keys():
                raise ValueError("Типы платформ в сеансе не совпадают")
            self.session, self.ids = session, ids
        elif session != self.session:
            raise ValueError("Изменилась сессия Gazebo")
        elif kind == "ready" and not self.ready:
            self.ready = True
        elif kind == "stopped":
            self.ended = True
        elif not self.ready or kind not in ("frame", "paused", "resumed"):
            raise ValueError("Неожиданный переход состояния Gazebo")
        elif kind == "frame":
            seq, stamp = event.get("sequence"), event.get("sim_time_s")
            if (type(seq) is not int or seq != self.sequence + 1 or not finite(stamp)
                    or stamp < 0 or stamp <= self.last_time):
                raise ValueError("Нарушена последовательность измерений Gazebo")
            rows = event.get("vehicles")
            if (not isinstance(rows, list) or len(rows) != len(self.ids)
                    or {v["id"] for v in rows} != self.ids):
                raise ValueError("Получен неполный набор платформ")
            for row in rows:
                _, sensor, unit = TYPES[row["id"]]
                if (not all(finite(row.get(k)) for k in ("x_m", "y_m", "z_m", "speed_mps", "value"))
                        or row.get("sensor") != sensor or row.get("unit") != unit
                        or not isinstance(row.get("name"), str)):
                    raise ValueError("Неверные показания или единицы измерения")
            self.sequence, self.last_time = seq, stamp
        return kind


class FleetSession(QObject):
    measurement = Signal(dict)
    state = Signal(str, str)
    finished = Signal(bool, str)
    first_frame = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        if sys.platform == "linux":
            self.process.setUnixProcessParameters(QProcess.UnixProcessFlag.CreateNewSession)
        self.process.readyReadStandardOutput.connect(self._receive)
        self.process.readyReadStandardError.connect(self._diagnose)
        self.process.errorOccurred.connect(self._process_error)
        self.process.finished.connect(self._exit)
        self.guard = QTimer(self, interval=500)
        self.guard.timeout.connect(self._watch)
        self.kill_timer = QTimer(self, singleShot=True, interval=7000)
        self.kill_timer.timeout.connect(self._kill)
        self.process.started.connect(self._started)
        self.active = self.paused = self.stopping = False
        self.failure = self.diagnostics = ""
        self.group = None
        self.stream = Stream()

    def start(self, manifest: Path, folder: Path, transport: str):
        if self.active:
            return
        self.group = None
        self.stream = Stream()
        self.failure = self.diagnostics = ""
        self.active, self.stopping, self.paused = True, False, False
        self.deadline = time.monotonic() + 55
        self.state.emit("starting", "Открываем мир и ждём показаний…")
        if sys.platform != "linux" or not (LESSON / "fleet_lesson.py").is_file():
            self._reject("Для 3D-полигона нужна среда Ubuntu с Gazebo Harmonic и ROS 2 Jazzy.")
            return
        env = QProcessEnvironment.systemEnvironment()
        # Launch only our trusted controller, using host libraries rather than frozen Qt.
        for key in env.keys():
            if key.startswith(("PYTHON", "QT_", "QML", "_PYI_", "LD_LIBRARY_PATH", "VIRTUAL_ENV")):
                env.remove(key)
        env.insert("PYTHONUTF8", "1")
        self.process.setProcessEnvironment(env)
        self.guard.start()
        self.process.start("/usr/bin/python3", [
            "-sBu", str(LESSON / "fleet_lesson.py"), "--managed-group", "--transport", transport,
            "--manifest", str(manifest.absolute()), "--output-dir", str(folder.absolute()),
        ])

    def _started(self):
        self.group = self.process.processId()
        if self.stopping:
            self.process.closeWriteChannel()

    def _watch(self):
        if not self.stopping and not self.paused and time.monotonic() > self.deadline:
            self._reject("Истекло время ожидания данных. Проверьте среду и повторите запуск.")

    def _diagnose(self):
        raw = bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace")
        self.diagnostics = (self.diagnostics + raw)[-3000:]

    def _receive(self):
        if self.failure:
            self.process.readAllStandardOutput()
            return
        try:
            while self.process.canReadLine():
                raw = bytes(self.process.readLine(MAX_LINE + 1))
                if not raw.endswith(b"\n") or len(raw) > MAX_LINE:
                    raise ValueError("Слишком длинное событие симулятора")
                event = json.loads(raw)
                kind = self.stream.accept(event)
                if self.stopping:
                    continue
                if kind == "frame":
                    self.deadline = time.monotonic() + 6
                    self.measurement.emit(event)
                    if self.stream.sequence == 1:
                        self.state.emit("live", "Поступают измерения")
                        self.first_frame.emit()
                elif kind in ("paused", "resumed"):
                    self.deadline = time.monotonic() + 6
                    self.paused = kind == "paused"
                    self.state.emit("paused" if self.paused else "live",
                                    "Пауза в Gazebo" if self.paused else "Измерения возобновлены")
            if self.process.bytesAvailable() > MAX_LINE:
                raise ValueError("Нет границы сообщения")
        except (ValueError, KeyError, TypeError, RecursionError, OverflowError) as error:
            self._reject(str(error)[:400])

    def toggle_pause(self):
        if self.active and not self.stopping and self.stream.sequence:
            self.process.write(b"resume\n" if self.paused else b"pause\n")

    def _reject(self, message):
        self.failure = message or "Ошибка учебного сеанса"
        if self.process.state() == QProcess.ProcessState.NotRunning:
            self._complete()
        else:
            self.stop()

    def stop(self):
        if self.active and not self.stopping:
            self.stopping = True
            self.guard.stop()
            self.state.emit("stopping", self.failure or "Завершаем занятие…")
            if self.process.state() == QProcess.ProcessState.Running:
                self.process.write(b"stop\n")
                self.process.closeWriteChannel()
            self.kill_timer.start()

    def _kill(self):
        pid = self.process.processId()
        if pid and pid == self.group and sys.platform == "linux":
            try:
                if os.getsid(pid) == pid == os.getpgid(pid):
                    os.killpg(pid, signal.SIGKILL)
                    return
            except ProcessLookupError:
                return
        if pid:
            self.process.kill()

    def _process_error(self, code):
        if code == QProcess.ProcessError.FailedToStart:
            self._reject("Не удалось запустить системный Python 3.")

    def _exit(self, code, status):
        if not self.active:
            return
        self._diagnose()
        self._receive()
        if not self.active:
            return
        # A stop request is not an acknowledgement. A forced exit leaves an
        # incomplete journal even if it followed the user's Stop action.
        if status != QProcess.ExitStatus.NormalExit or code != 0 or not self.stream.ended:
            self.failure = self.failure or "Контроллер завершился без штатной остановки"
        self._complete()

    def _complete(self):
        if not self.active:
            return
        self.guard.stop()
        self.kill_timer.stop()
        self.active = self.stopping = self.paused = False
        self.group = None
        ok = not self.failure
        message = self.failure or f"Сеанс завершён · получено кадров {self.stream.sequence}"
        self.state.emit("idle" if ok else "error", message)
        self.finished.emit(ok, message)

    def shutdown(self):
        if not self.active:
            return
        self.stop()
        if not self.process.waitForFinished(7000) and self.process.processId():
            self._kill()
            self.process.waitForFinished(700)
