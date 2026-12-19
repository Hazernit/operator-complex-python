"""Опциональное занятие Gazebo в основном окне Desktop."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import sys
from time import monotonic

from PySide6.QtCore import QPointF, QProcess, QProcessEnvironment, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkProxy, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .dashboard_data import DashboardStatus
from .dashboard_v2 import DashboardV2Client
from .design import COLORS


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
        center = self.width() / 2
        half = max(1, center - 30)
        axis = self.height() / 2
        painter.setPen(QPen(QColor(COLORS["muted"]), 1.5))
        painter.drawLine(QPointF(center - half, axis), QPointF(center + half, axis))
        for mark in (center - half, center, center + half):
            painter.drawLine(QPointF(mark, axis - 7), QPointF(mark, axis + 7))
        if self.x_m is not None:
            x = center + half * max(-1.0, min(1.0, self.x_m))
            painter.setBrush(QColor(COLORS["accent"]))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(x, axis), 10, 10)


class GazeboLessonPage(QWidget):
    START_TIMEOUT_S = 18
    STOP_TIMEOUT_MS = 3300

    def __init__(self, back, parent=None):
        super().__init__(parent)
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

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        buttons = QHBoxLayout()
        back_button = QPushButton("К локальным моделям и записям")
        back_button.clicked.connect(back)
        buttons.addWidget(back_button)
        buttons.addStretch()
        self.launch_button = QPushButton("Запустить маятник", objectName="primary")
        self.launch_button.clicked.connect(self.start)
        buttons.addWidget(self.launch_button)
        self.stop_button = QPushButton("Завершить занятие")
        self.stop_button.clicked.connect(self.stop)
        self.stop_button.setEnabled(False)
        buttons.addWidget(self.stop_button)
        layout.addLayout(buttons)
        layout.addWidget(QLabel("Учебная сцена · Маятник", objectName="heading"))
        description = QLabel("Наблюдайте, как груз проходит через положение равновесия и меняет направление.")
        description.setWordWrap(True)
        layout.addWidget(description)
        self.status = QLabel("Сцена остановлена", objectName="commandStatus")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        layout.addWidget(QLabel("Горизонтальное отклонение X · от −1 до +1 м", objectName="muted"))
        self.track = PendulumTrack()
        layout.addWidget(self.track, 1)
        self.reading = QLabel("Показаний пока нет")
        self.reading.setWordWrap(True)
        layout.addWidget(self.reading)

    def start(self):
        if self._process.state() != QProcess.ProcessState.NotRunning:
            return
        if sys.platform != "linux":
            self._show_unavailable("Провайдер этого занятия доступен на Linux.")
            return
        configured = os.environ.get("OPERATOR_SIMULATION_PYTHON")
        python = configured or (None if getattr(sys, "frozen", False) else sys.executable)
        if not python or not Path(python).is_absolute() or not Path(python).is_file():
            self._show_unavailable("Укажите Python с Backend и Gazebo в OPERATOR_SIMULATION_PYTHON.")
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
        self._started_at = monotonic()
        self._ready = self._stopping = False
        self._failure = None
        self._stderr = ""
        self.status.setToolTip("")
        self.launch_button.setEnabled(False)
        self.stop_button.setEnabled(True)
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
            self._ready = True
            reading = card.reading
            self.status.setText("Simulation · Gazebo · Dashboard v2")
            self.track.set_position(reading.position.x)
            received_at = reading.observed_at.strftime("%H:%M:%S.%f")[:-3]
            self.reading.setText(
                f"X {reading.position.x:+.3f} м   Y {reading.position.y:+.3f} м   "
                f"получено {received_at} UTC",
            )
        finally:
            reply.deleteLater()

    def _show_unavailable(self, message):
        self.status.setText(message)
        self.track.set_position(None)
        self.reading.setText("Нет актуальных показаний")

    def _cancel_polling(self):
        self._poller.stop()
        if self._reply is not None:
            reply, self._reply = self._reply, None
            reply.abort()
            reply.deleteLater()

    def stop(self):
        if self._process.state() == QProcess.ProcessState.NotRunning or self._stopping:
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
        self.status.setToolTip(self._stderr.strip())
        self.launch_button.setEnabled(True)
        self.stop_button.setEnabled(False)

    def shutdown(self):
        self.stop()
        if not self._process.waitForFinished(self.STOP_TIMEOUT_MS):
            self._kill_owned_group()
            self._process.waitForFinished(700)
