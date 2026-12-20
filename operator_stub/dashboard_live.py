"""Read-only local Dashboard. Network state and cursors belong to one worker thread."""

from __future__ import annotations

import asyncio
from collections import deque
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from threading import Lock

from PySide6.QtCore import QPointF, QProcess, QProcessEnvironment, QThread, QTimer, Qt, Signal, Slot
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QLabel, QPushButton, QSpinBox,
    QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from .dashboard_data import DashboardConnection, DashboardStatus
from .design import COLORS

from .dashboard_fixture import DashboardFixtureWindow
from .dashboard_v1 import DashboardV1Client, UpdateResult

LIMIT = 256 * 1024


class LiveSource(QThread):
    changed = Signal(object)
    failed = Signal(str)

    def __init__(self, port: int, parent=None):
        super().__init__(parent)
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Ожидается номер локального порта")
        self.endpoint = f"127.0.0.1:{port}"
        self._guard = Lock()
        self._task = None

    def stop(self):
        self.requestInterruption()
        with self._guard:
            if self._task is not None:
                self._task.get_loop().call_soon_threadsafe(self._task.cancel)

    def run(self):
        try:
            asyncio.run(self._watch())
        except asyncio.CancelledError:
            pass
        except ImportError:
            self.failed.emit("Нет сетевых модулей. Установите расширение dashboard для Desktop.")
        except Exception:
            self.failed.emit("Ошибка локального клиента. Проверьте версии сетевых модулей.")

    async def _watch(self):
        with self._guard:
            if self.isInterruptionRequested():
                return
            self._task = asyncio.current_task()
        try:
            await self._receive()
        finally:
            with self._guard:
                self._task = None

    async def _receive(self):
        import httpx
        from websockets.asyncio.client import connect
        from websockets.exceptions import WebSocketException

        class LocalConnection(connect):
            def process_redirect(self, exc):
                return exc  # Even a redirect from loopback must never select a different server.

        client = DashboardV1Client(source_label=f"Учебные данные · {self.endpoint} · только чтение")
        last = None

        def deliver():
            nonlocal last
            view = client.view(datetime.now(timezone.utc))
            if view != last:
                self.changed.emit(view)
                last = view

        async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=2) as http:
            delay = 0.25
            while not self.isInterruptionRequested():
                client.begin_sync()
                deliver()
                try:
                    async with asyncio.timeout(3):
                        async with http.stream(
                            "GET", f"http://{self.endpoint}/api/v1/vehicles",
                            headers={"Accept-Encoding": "identity"},
                        ) as response:
                            response.raise_for_status()
                            raw = bytearray()
                            async for chunk in response.aiter_raw():
                                if len(raw) + len(chunk) > LIMIT:
                                    raise ValueError("Снимок слишком большой")
                                raw.extend(chunk)
                    if client.accept_snapshot(bytes(raw)):
                        url = f"ws://{self.endpoint}{client.cursor.subscription_path}"
                        async with LocalConnection(
                            url, proxy=None, open_timeout=2, close_timeout=0.4,
                            max_size=LIMIT, compression=None, ping_interval=4, ping_timeout=3,
                        ) as socket:
                            deliver()
                            while not self.isInterruptionRequested():
                                try:
                                    frame = await asyncio.wait_for(socket.recv(), timeout=0.2)
                                except TimeoutError:
                                    deliver()  # Mark a quiet source stale even without a new frame.
                                    continue
                                result = client.receive(frame)
                                if result in (UpdateResult.RESYNC, UpdateResult.ERROR):
                                    break
                                if result == UpdateResult.APPLIED:
                                    delay = 0.25
                                deliver()
                                await asyncio.sleep(0.02)  # Bound GUI work and allow cancellation.
                except (httpx.HTTPError, WebSocketException, OSError, ValueError, TimeoutError):
                    client.connection_lost("Связь потеряна. Повторное подключение…")
                deliver()
                await asyncio.sleep(delay)
                delay = min(delay * 2, 4)


class ObservationMap(QWidget):
    """Fixed local scene. Only fresh observations within the visible area get markers."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(190)
        self.setAccessibleName("Карта учебных наблюдений в локальных координатах")
        self.markers = ()

    def update_view(self, view):
        self.markers = tuple(
            (item.platform.name, item.reading.position)
            for item in view.platforms
            if item.status == DashboardStatus.READY and item.reading.position is not None
            and 0 <= item.reading.position.x <= 100 and 0 <= item.reading.position.y <= 60
        )
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(COLORS["sidebar"]))
        left, top = 32, 32
        width, height = self.width() - 64, self.height() - 52
        painter.setPen(QColor(COLORS["muted"]))
        painter.drawText(12, 18, "Локальные координаты, м   /   X 0–100   ·   Y 0–60   /   Только свежие показания")
        painter.setPen(QPen(QColor(COLORS["line"]), 0.6))
        for i in range(11):
            x = left + width * i / 10
            painter.drawLine(QPointF(x, top), QPointF(x, top + height))
        for i in range(7):
            y = top + height * i / 6
            painter.drawLine(QPointF(left, y), QPointF(left + width, y))
        for name, point in self.markers:
            x, y = left + width * point.x / 100, top + height * (1 - point.y / 60)
            painter.setBrush(QColor(COLORS["accent"]))
            painter.setPen(QPen(QColor(COLORS["canvas"]), 2))
            painter.drawEllipse(QPointF(x, y), 6, 6)
            painter.setPen(QColor(COLORS["text"]))
            label = painter.fontMetrics().elidedText(name, Qt.TextElideMode.ElideRight, 130)
            offset = 10 if x < self.width() - 150 else -10 - painter.fontMetrics().horizontalAdvance(label)
            painter.drawText(QPointF(x + offset, y + 4), label)
        painter.end()


class ObservationHistory(QWidget):
    """Keep distinct fresh observations for one uninterrupted read-only subscription."""
    LIMIT = 60

    def __init__(self):
        super().__init__()
        self.tracks = {}
        self.roster = {}
        layout = QVBoxLayout(self)
        filters = QHBoxLayout()
        self.model = QComboBox()
        self.model.setAccessibleName("Платформа для просмотра истории")
        self.model.setMinimumContentsLength(12)
        self.model.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.model.currentIndexChanged.connect(self._select)
        filters.addWidget(self.model, 1)
        filters.addWidget(QLabel(f"До {self.LIMIT} измерений за текущее подключение, сначала новые", objectName="muted"))
        layout.addLayout(filters)
        self.table = QTableWidget(0, 6)
        self.table.setAccessibleName("История измерений выбранной платформы")
        self.table.setHorizontalHeaderLabels(("Время, UTC", "X / Y, м", "Курс, °", "Скорость, м/с", "Заряд, %", "Связь, %"))
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

    def clear(self):
        self.roster.clear()
        self.tracks.clear()
        self.model.clear()
        self.table.setRowCount(0)

    def update_view(self, view):
        if view.connection != DashboardConnection.CONNECTED:
            self.clear()
            return
        roster = {p.platform.id: p.platform.name for p in view.platforms}
        if roster != self.roster:
            selected = self.model.currentData()
            self.roster = roster
            self.tracks = {key: self.tracks[key] if key in self.tracks else deque(maxlen=self.LIMIT)
                           for key in roster}
            self.model.blockSignals(True)
            self.model.clear()
            for key, name in roster.items():
                self.model.addItem(f"{name} ({key})", key)
            if selected in roster:
                self.model.setCurrentIndex(self.model.findData(selected))
            self.model.blockSignals(False)
            self._select()
        for item in view.platforms:
            if item.status != DashboardStatus.READY:
                continue
            reading = item.reading
            track = self.tracks[item.platform.id]
            if track and reading.observed_at <= track[0].observed_at:
                continue
            track.appendleft(reading)
            if item.platform.id == self.model.currentData():
                if self.table.rowCount() == self.LIMIT:
                    self.table.removeRow(self.LIMIT - 1)
                self.table.insertRow(0)
                self._row(0, reading)

    def _select(self):
        readings = self.tracks.get(self.model.currentData(), ())
        self.table.setRowCount(len(readings))
        for row, reading in enumerate(readings):
            self._row(row, reading)

    def _row(self, row, reading):
        position = reading.position
        fields = (reading.heading_deg, reading.speed_mps, reading.battery_percent, reading.link_quality_percent)
        values = (
            reading.observed_at.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            f"{position.x:g} / {position.y:g}" if position else "—",
            *("—" if value is None else f"{value:g}" for value in fields),
        )
        for column, text in enumerate(values):
            item = QTableWidgetItem(text)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, column, item)


class LiveDashboard(DashboardFixtureWindow):
    """Separate observer window. No values are written into the local mission or its map."""

    def __init__(self, parent):
        super().__init__(live=True)
        self.setParent(parent, Qt.WindowType.Window)
        self.setWindowTitle("Оператор · Локальная телеметрия")
        self.resize(990, 555)
        self.map_view = ObservationMap()
        self.history = ObservationHistory()
        self.views = QTabWidget()
        self.views.addTab(self.map_view, "Карта")
        self.views.addTab(self.history, "История показаний")
        self.layout().insertWidget(2, self.views, 3)
        self.layout().setStretch(3, 2)
        self.view_changed.connect(self.map_view.update_view)
        self.view_changed.connect(self.history.update_view)
        self.source.setText("Dashboard v1  /  Только чтение")
        self.status.setText("Запустите учебный сервер или укажите порт уже открытого локального API.")
        self._worker = None
        self._owned = QProcess(self)
        self._owned.readyReadStandardOutput.connect(self._port_announced)
        self._owned.readyReadStandardError.connect(self._owned.readAllStandardError)
        self._owned.finished.connect(self._exited)
        self._owned.errorOccurred.connect(self._process_error)
        self._deadline = QTimer(self, interval=12000, singleShot=True)
        self._deadline.timeout.connect(self._timeout)
        controls = QHBoxLayout()
        self.demo = QPushButton("Запустить учебный сервер", objectName="primary")
        self.demo.clicked.connect(self._launch)
        controls.addWidget(self.demo)
        controls.addStretch()
        controls.addWidget(QLabel("127.0.0.1"))
        self.port = QSpinBox(minimum=1, maximum=65535, value=8000)
        self.port.setStyleSheet("QSpinBox { background: #211b15; color: #f5dfb3; padding: 5px; }")
        self.port.setAccessibleName("Локальный порт API")
        controls.addWidget(self.port)
        self.connect_button = QPushButton("Подключиться")
        self.connect_button.clicked.connect(self._connect)
        controls.addWidget(self.connect_button)
        self.disconnect_button = QPushButton("Отключиться")
        self.disconnect_button.clicked.connect(self.shutdown)
        controls.addWidget(self.disconnect_button)
        self.layout().addLayout(controls)
        self._busy(False)

    def _busy(self, busy):
        for widget in (self.demo, self.port, self.connect_button):
            widget.setEnabled(not busy)
        self.disconnect_button.setEnabled(busy)

    def _launch(self):
        frozen = getattr(sys, "frozen", False)
        python = sys.executable if frozen else os.environ.get("OPERATOR_SIMULATION_PYTHON") or sys.executable
        if not Path(python).is_absolute() or not Path(python).is_file():
            self.status.setText("Задайте OPERATOR_SIMULATION_PYTHON с установленным Backend.")
            return
        env = QProcessEnvironment.systemEnvironment()
        self._owned.setProcessEnvironment(env)
        self._busy(True)
        self.status.setText("Запуск учебного сервера…")
        self._deadline.start()
        self._owned.start(python, ["--dashboard-child"] if frozen else ["-m", "backend.desktop_demo"])

    def _port_announced(self):
        if not self._deadline.isActive() or not self._owned.canReadLine():
            return
        try:
            port = json.loads(bytes(self._owned.readLine()))["port"]
        except (ValueError, KeyError, TypeError):
            return
        if type(port) is int and 1 <= port <= 65535 and self._worker is None:
            self.port.setValue(port)
            self._connect()

    def _connect(self):
        if self._worker is not None:
            return
        self._busy(True)
        self._worker = LiveSource(self.port.value(), self)
        self._worker.changed.connect(self._display)
        self._worker.failed.connect(self._failed)
        self._worker.start()

    @Slot(object)
    def _display(self, view):
        if self.sender() is self._worker and self._worker is not None:
            if view.platforms and not view.error:
                self._deadline.stop()
            self.view_changed.emit(view)

    @Slot(str)
    def _failed(self, message):
        if self.sender() is self._worker and self._worker is not None:
            self.shutdown()
            self.status.setText(message)

    def _timeout(self):
        self.shutdown()
        self.status.setText("Сервер не передал данные за 12 секунд. Проверьте установку Backend.")

    def _process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._exited()

    def _exited(self):
        if self.disconnect_button.isEnabled():
            self.shutdown()
            self.status.setText("Учебный сервер завершился. Проверьте Backend и повторите запуск.")

    def shutdown(self):
        self._deadline.stop()
        self._busy(False)
        worker, self._worker = self._worker, None
        if worker is not None:
            worker.stop()
            worker.wait()
            worker.deleteLater()
        if self._owned.state() != QProcess.ProcessState.NotRunning:
            self._owned.closeWriteChannel()
            if not self._owned.waitForFinished(2000):
                self._owned.kill()
                self._owned.waitForFinished(1000)
        self.table.setRowCount(0)
        self.history.clear()
        self.map_view.markers = ()
        self.map_view.update()
        self.source.setText("Dashboard v1  /  Только чтение")
        self.status.setText("Отключено")

    def closeEvent(self, event):
        self.shutdown()
        super().closeEvent(event)
