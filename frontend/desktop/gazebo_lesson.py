"""Опциональное занятие Gazebo в основном окне Desktop."""

from collections import deque
from datetime import datetime, timezone
from html import escape
import json
from math import sqrt
import os
from pathlib import Path
import signal
import sys
from time import monotonic

from PySide6.QtCore import QPointF, Signal, QProcess, QProcessEnvironment, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QPainter, QPen, QRadialGradient, QStandardItem
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkProxy, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from operator_stub.dashboard_data import DashboardStatus
from operator_stub.dashboard_v2 import DashboardV2Client
from .design import COLORS
from .panels import SceneLayout, WrappingRow


class PendulumTrack(QWidget):
    """Горизонтальная проекция положения груза на ось X."""

    def __init__(self):
        super().__init__()
        self.x_m = None
        self.setMinimumHeight(100)
        self.setAccessibleName("Проекция отклонения маятника по оси X")

    def set_position(self, value):
        self.x_m = value
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Geometry in metres from backend/simulation/pendulum.sdf. Only a fresh
        # Dashboard X sample determines the bob position. No local time stepping.
        width, height = self.width(), self.height()
        if self.x_m is None:
            painter.setPen(QColor(COLORS["muted"]))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Ожидание координат Gazebo")
            return
        scale = min(width / 3.9, height / 3.5)
        origin = QPointF(width * .5, height * .76)

        def project(x, y, z=0.0):
            return origin + QPointF((x - .56 * y) * scale, (.17 * x + .32 * y - z) * scale)

        grid = QColor(COLORS["line"])
        painter.setPen(QPen(grid, 1))
        for index in range(-5, 6):
            offset = index * .25
            painter.drawLine(project(-1.25, offset), project(1.25, offset))
            painter.drawLine(project(offset, -1.25), project(offset, 1.25))
        painter.setPen(QPen(QColor(COLORS["control"]), 1.5))
        painter.drawLine(project(-1, 0), project(1, 0))
        for x in (-1, 0, 1):
            tick = project(x, 0)
            painter.drawLine(tick, tick + QPointF(0, 5))
            painter.drawText(tick + QPointF(-10, 21), f"{x} м")

        length, radius = 1.3, .16 * scale
        x = self.x_m
        if abs(x) > length:
            return
        pivot = project(0, 0, 2.4)
        bob = project(x, 0, 2.4 - sqrt(length ** 2 - x ** 2))
        shadow = project(x, 0)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 85))
        painter.drawEllipse(shadow, radius, .29 * radius)
        painter.setPen(QPen(QColor(COLORS["muted"]), max(2, scale * .04)))
        painter.drawLine(pivot, bob)
        painter.setPen(QPen(QColor(COLORS["accent"]), 2))
        painter.setBrush(QColor(COLORS["surface"]))
        painter.drawEllipse(pivot, 6, 6)
        gradient = QRadialGradient(bob, 1.2 * radius, bob - QPointF(.36 * radius, .38 * radius))
        gradient.setColorAt(0, QColor(COLORS["text"]))
        gradient.setColorAt(.55, QColor(COLORS["accent"]))
        gradient.setColorAt(1, QColor(COLORS["accent_soft"]))
        painter.setBrush(gradient)
        painter.drawEllipse(bob, radius, radius)


class PositionHistory(QWidget):
    """Signed X coordinates from the last 100 distinct Dashboard samples."""

    def __init__(self):
        super().__init__()
        self.samples = deque(maxlen=100)
        self.cursor = None
        self.setMinimumHeight(36)
        self.setAccessibleName("Отклонение груза по оси X, от −1 до +1 м")

    def record(self, cursor, position):
        if cursor != self.cursor or (position is None and self.samples and self.samples[-1] is not None):
            self.samples.append(position)
            self.cursor = cursor
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        mid = self.height() / 2
        painter.setPen(QPen(QColor(COLORS["line"]), 1))
        painter.drawLine(QPointF(0, mid), QPointF(self.width(), mid))
        painter.setPen(QPen(QColor(COLORS["accent"]), 2))
        previous = None
        for index, value in enumerate(self.samples):
            if value is None:
                previous = None
                continue
            x = self.width() * index / max(1, len(self.samples) - 1)
            point = QPointF(x, mid - (mid - 2) * max(-1, min(1, value)))
            if previous is not None:
                painter.drawLine(previous, point)
            previous = point


class GazeboLessonPage(SceneLayout):
    live_changed = Signal(bool)
    START_TIMEOUT_S = 18
    STOP_TIMEOUT_MS = 3300
    JOURNAL_LIMIT = 100

    def __init__(self, back, parent=None, *, journal=None):
        super().__init__(parent, journal=journal)
        self._client = DashboardV2Client()
        self._port = None
        self._reply = None
        self._group = None
        self._started_at = 0.0
        self._ready = False
        self._stopping = False
        self._failure = None
        self._network = QNetworkAccessManager(self)
        self._network.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))

        self._process = QProcess(self)
        if sys.platform == "linux":
            self._process.setUnixProcessParameters(QProcess.UnixProcessFlag.CreateNewSession)
        self._process.started.connect(self._remember_group)
        self._process.readyReadStandardOutput.connect(self._read_worker)
        self._process.readyReadStandardError.connect(self._read_error)
        self._process.errorOccurred.connect(self._process_error)
        self._process.finished.connect(self._finished)

        self._poller = QTimer(self, interval=160)
        self._poller.timeout.connect(self._poll)
        self._kill_timer = QTimer(self, singleShot=True, interval=self.STOP_TIMEOUT_MS)
        self._kill_timer.timeout.connect(self._kill_owned_group)
        self._stderr = ""

        self.stage.addWidget(self._label("Схема маятника · X по данным Gazebo", "muted"))
        self.track = PendulumTrack()
        self.stage.addWidget(self.track, 1)
        controls = WrappingRow()
        buttons = QHBoxLayout()
        buttons.setSpacing(controls.row.spacing())
        back_button = QPushButton("К моделям и записям")
        back_button.clicked.connect(back)
        controls.row.addWidget(back_button, 0, Qt.AlignmentFlag.AlignLeft)
        buttons.addStretch()
        self.launch_button = QPushButton("Запустить маятник", objectName="primary")
        self.launch_button.clicked.connect(self.start)
        buttons.addWidget(self.launch_button)
        self.stop_button = QPushButton("Завершить занятие")
        self.stop_button.clicked.connect(self.stop)
        self.stop_button.setEnabled(False)
        buttons.addWidget(self.stop_button)
        controls.row.addLayout(buttons, 1)
        self.stage.addWidget(controls)
        self.status = self._label("Сцена остановлена", "muted")
        self.reading = self._label("Показаний пока нет", "sceneValue")
        self._stream_live = False
        self.history = PositionHistory()
        self.telemetry.addWidget(self.status)
        self.telemetry.addWidget(self.reading)
        self.telemetry.addWidget(self.history, 1)

    def _record_event(self, kind, message, detail=None):
        now = datetime.now(timezone.utc)
        item = QStandardItem(f"{now:%H:%M:%S}  {message}")
        item.setData(kind, Qt.ItemDataRole.UserRole)
        item.setToolTip(f"<qt>{escape(detail or message)}</qt>")
        if self.journal.rowCount() >= self.JOURNAL_LIMIT:
            self.journal.removeRow(0)
        self.journal.appendRow(item)

    def _reject_start(self, message):
        self._show_unavailable(message)
        self._record_event("error", "Ошибка запуска занятия", message)

    @property
    def session_active(self):
        return self._process.state() != QProcess.ProcessState.NotRunning

    def start(self):
        if self.session_active:
            return
        if sys.platform != "linux":
            self._reject_start("Провайдер этого занятия доступен на Linux.")
            return
        configured = os.environ.get("OPERATOR_SIMULATION_PYTHON")
        python = configured or (None if getattr(sys, "frozen", False) else sys.executable)
        if not python or not Path(python).is_absolute() or not Path(python).is_file():
            self._reject_start("Укажите Python с Backend и Gazebo в OPERATOR_SIMULATION_PYTHON.")
            return

        env = QProcessEnvironment.systemEnvironment()
        if getattr(sys, "frozen", False):
            # Recover the host library search path before opening the separate Python runtime.
            env.remove("LD_LIBRARY_PATH")
            if env.contains("LD_LIBRARY_PATH_ORIG"):
                env.insert("LD_LIBRARY_PATH", env.value("LD_LIBRARY_PATH_ORIG"))
        env.insert("PYTHONIOENCODING", "utf-8")
        self._process.setProcessEnvironment(env)
        self._client = DashboardV2Client()
        self._port = None
        self.history.samples.clear()
        self.history.cursor = None
        self.history.update()
        self._started_at = monotonic()
        self._ready = self._stopping = False
        self._failure = None
        self._stderr = ""
        self.status.setToolTip("")
        self.launch_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self._record_event("start", "Запрошен запуск занятия")
        self._show_unavailable("Запуск Gazebo. Ожидание одометрии…")
        self._poller.start()
        self._process.start(python, ["-m", "backend.simulation.pendulum"])

    def _remember_group(self):
        self._group = self._process.processId()

    def _read_error(self):
        chunk = bytes(self._process.readAllStandardError()).decode("utf-8", errors="replace")
        self._stderr = (self._stderr + chunk)[-4000:]

    def _read_worker(self):
        while self._process.canReadLine():
            line = bytes(self._process.readLine())
            try:
                report = json.loads(line)
            except ValueError:
                continue
            if not isinstance(report, dict) or self._stopping:
                continue
            error = report.get("error")
            if isinstance(error, str):
                self._failure = error
                self._show_unavailable(error)
            port = report.get("port")
            if self._port is None and type(port) is int and 0 < port <= 65535:
                self._port = port

    def _poll(self):
        if self._stopping or self._process.state() == QProcess.ProcessState.NotRunning:
            return
        if not self._ready and monotonic() - self._started_at > self.START_TIMEOUT_S:
            self._failure = "Gazebo не передал одометрию за отведённое время."
            self.stop()
        elif self._port is not None and self._reply is None:
            request = QNetworkRequest(QUrl(f"http://127.0.0.1:{self._port}/api/v2/vehicles"))
            request.setTransferTimeout(700)
            request.setAttribute(
                QNetworkRequest.Attribute.RedirectPolicyAttribute, QNetworkRequest.RedirectPolicy.ManualRedirectPolicy,
            )
            reply = self._network.get(request)
            self._reply = reply
            reply.finished.connect(lambda: self._receive(reply))

    def _receive(self, reply):
        if self._reply is not reply:
            return
        self._reply = None
        try:
            if reply.error() != QNetworkReply.NetworkError.NoError:
                self._client.connection_lost("Dashboard недоступен")
                if self._ready:
                    self._show_unavailable("Связь с локальным Dashboard потеряна.")
                return
            code = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
            if code != 200 or not self._client.accept_snapshot(bytes(reply.readAll())):
                self._show_unavailable("Получен некорректный снимок Dashboard v2.")
                return
            cards = self._client.view(datetime.now(timezone.utc)).platforms
            card = next((row for row in cards if row.platform.id == "pendulum-bob"), None)
            if card is None or card.platform.source != "simulation":
                self._show_unavailable("Ожидание данных маятника из Gazebo…")
                return
            if card.status != DashboardStatus.READY or card.reading.position is None:
                self._show_unavailable(
                    "Телеметрия Gazebo устарела." if self._ready else "Ожидание одометрии Gazebo…",
                )
                return
            if not self._stream_live:
                if self._ready:
                    self._record_event("recovered", "Телеметрия восстановлена")
                else:
                    self._record_event("first_reading", "Первые данные Gazebo")
            self._ready = True
            reading = card.reading
            self.status.setText("Simulation · Gazebo · Dashboard v2")
            self.track.set_position(reading.position.x)
            self.values["Данные"].setText("Доступны")
            self.values["Сессия"].setText("Учебная")
            self._set_live(True)
            self.history.record(self._client.cursor, reading.position.x)
            received_at = reading.observed_at.strftime("%H:%M:%S.%f")[:-3]
            self.reading.setText(
                f"X {reading.position.x:+.3f} м   Y {reading.position.y:+.3f} м   "
                f"получено {received_at} UTC",
            )
        finally:
            reply.deleteLater()

    def _set_live(self, live):
        if self._stream_live != live:
            self._stream_live = live
            self.live_changed.emit(live)

    def _show_unavailable(self, message):
        self.status.setText(message)
        self.track.set_position(None)
        self.history.record(None, None)
        self.values["Данные"].setText("Нет показаний")
        active = self._process.state() != QProcess.ProcessState.NotRunning
        if active and not self._stopping and self._stream_live:
            self._record_event("lost", "Потеря телеметрии", message)
        self.values["Сессия"].setText("Ожидание" if active else "Остановлена")
        self._set_live(False)
        self.reading.setText("Нет актуальных показаний")

    def _cancel_polling(self):
        self._poller.stop()
        if self._reply is not None:
            reply, self._reply = self._reply, None
            reply.abort()
            reply.deleteLater()

    def stop(self):
        if not self.session_active or self._stopping:
            return
        self._stopping = True
        self._cancel_polling()
        self.stop_button.setEnabled(False)
        self._show_unavailable(self._failure or "Завершение занятия…")
        self._process.closeWriteChannel()
        self._kill_timer.start()

    def _kill_owned_group(self):
        if self._group:
            try:
                os.killpg(self._group, signal.SIGKILL)
            except ProcessLookupError:
                pass
        elif self._process.state() != QProcess.ProcessState.NotRunning:
            self._process.kill()

    def _process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._failure = "Не удалось запустить Python учебного провайдера."
            self._finished()

    def _finished(self, *_):
        self._read_worker()
        self._cancel_polling()
        self._kill_timer.stop()
        # A forced exit of the Python child can leave descendants in its dedicated group.
        self._kill_owned_group()
        self._group = None
        if self._stopping:
            message = self._failure or "Сцена остановлена"
        else:
            message = self._failure or "Учебный провайдер завершился. Проверьте окружение Gazebo и Backend."
        self._show_unavailable(message)
        if self._stopping and self._failure is None:
            self._record_event("stopped", "Занятие завершено")
        else:
            self._record_event("error", "Ошибка занятия", message)
        self.status.setToolTip(self._stderr.strip())
        self.launch_button.setEnabled(True)
        self.stop_button.setEnabled(False)

    def shutdown(self):
        self.stop()
        if not self._process.waitForFinished(self.STOP_TIMEOUT_MS):
            self._kill_owned_group()
            self._process.waitForFinished(700)
