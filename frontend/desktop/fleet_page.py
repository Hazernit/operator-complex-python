"""Live instrument panel for the native interactive Gazebo view."""
from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import math
import re

from PySide6.QtCore import QPointF, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPen, QPolygonF, QStandardItem
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QPushButton, QSizePolicy, QWidget

from operator_stub.fleet_session import FleetSession, LESSON, TYPES
from .fleet_replay import lesson_folder
from .panels import SceneLayout


class Trails(QWidget):
    """Orbit a bounded plot of observed XYZ coordinates. Never extrapolate poses."""

    def __init__(self):
        super().__init__()
        self.points = {k: deque(maxlen=150) for k in TYPES}
        self.yaw, self.tilt, self.zoom = -.42, .69, 1.
        self.anchor = None
        self.setMinimumHeight(100)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.setAccessibleName("Траектории измеренных координат учебных моделей")
        self.setToolTip("Перетащите для вращения. Колесо меняет масштаб. Двойной щелчок сбрасывает вид.")
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def clear(self):
        for history in self.points.values():
            history.clear()
        self.update()

    def append(self, vehicle):
        track = self.points[vehicle["id"]]
        if vehicle.get("status", "valid") == "valid":
            track.append((vehicle["x_m"], vehicle["y_m"], vehicle["z_m"]))
        elif track and track[-1] is not None:
            # One separator per interruption. Never join across an unobserved path.
            track.append(None)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.anchor = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseReleaseEvent(self, event):
        self.anchor = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mouseDoubleClickEvent(self, event):
        self.yaw, self.tilt, self.zoom = -.42, .69, 1.
        self.update()

    def mouseMoveEvent(self, event):
        if self.anchor is not None:
            delta = event.position() - self.anchor
            self.anchor = event.position()
            self.yaw += delta.x() / 120
            self.tilt = min(1.52, max(.1, self.tilt + delta.y() / 120))
            self.update()

    def wheelEvent(self, event):
        self.zoom = min(2.5, max(.55, self.zoom * (1.12 if event.angleDelta().y() > 0 else .89)))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        factor = min(self.width() / 13, self.height() / 8) * self.zoom
        c, s = math.cos(self.yaw), math.sin(self.yaw)

        def project(x, y, z=0):
            return QPointF(self.width() / 2 + factor * (x*c - y*s),
                           self.height() * .59 - factor * ((x*s + y*c)*math.sin(self.tilt) + z*math.cos(self.tilt)))

        p.setPen(QPen(QColor("#3c4248"), 1))
        for i in range(-5, 6):
            p.drawLine(project(i, -4), project(i, 4))
        for i in range(-4, 5):
            p.drawLine(project(-5, i), project(5, i))
        if not any(self.points.values()):
            p.setPen(QColor("#e4c384"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Траектории появятся после запуска")
        for key, color in zip(TYPES, ("#ff9b67", "#ebcb78", "#61c7ec")):
            track = self.points[key]
            if not track:
                continue
            p.setPen(QPen(QColor(color), 2))
            segment = []
            for point in track:
                if point is None:
                    if len(segment) > 1:
                        p.drawPolyline(QPolygonF(segment))
                    segment = []
                else:
                    segment.append(project(*point))
            if not segment:
                continue
            if len(segment) > 1:
                p.drawPolyline(QPolygonF(segment))
            pos = segment[-1]
            p.setPen(QPen(QColor(color), 1, Qt.PenStyle.DotLine))
            p.drawLine(pos, project(*track[-1][:2]))
            p.setBrush(QColor(color))
            p.drawEllipse(pos, 5, 5)
            p.setPen(QColor(color))
            p.drawText(pos + QPointF(9, -5), TYPES[key][0])
        p.end()


class FleetPage(SceneLayout):
    live_changed = Signal(bool)

    def __init__(self, back, journal):
        super().__init__(journal=journal)
        self.session = FleetSession(self)
        self.folder = lesson_folder()
        self.last_recording = None
        self.manifest = LESSON / "fleet_models.json"
        self.values["Платформа"].setText("БПЛА · НРТК · БЭК")
        self.values["Данные"].setText("Нет показаний")
        self.status = self.values["Сессия"]

        def button(row, label, slot, kind=""):
            b = QPushButton(label, objectName=kind)
            b.clicked.connect(slot)
            row.addWidget(b)
            return b

        setup = QHBoxLayout()
        self.transport = QComboBox()
        self.transport.setAccessibleName("Канал одометрии моделей")
        self.transport.addItem("Gazebo Transport", "gazebo")
        self.transport.addItem("ROS 2 Jazzy", "ros2")
        self.transport.currentIndexChanged.connect(self._source)
        self._source()
        setup.addWidget(self.transport)
        self.models = button(setup, "Модели…", self.edit_models)
        self.restore = button(setup, "По умолчанию", self.reset_models)
        self.restore.setEnabled(False)
        setup.addStretch()
        self.stage.addLayout(setup)
        self.plot = Trails()
        self.stage.addWidget(self.plot, 1)
        self.hint = self._label("3D-мир откроется в Gazebo. Здесь видны измеренные траектории и показания.", "muted")
        self.hint.setAccessibleName("Состояние занятия")
        self.stage.addWidget(self.hint)
        actions = QHBoxLayout()
        self.start_button = button(actions, "Запустить 3D", self.start, "primary")
        self.pause = button(actions, "Пауза", self.session.toggle_pause)
        self.stop_button = button(actions, "Остановить", self.session.stop)
        self.back = button(actions, "К демо", back)
        self.stage.addLayout(actions)
        self.readings = {}
        for key in TYPES:
            item = self._label("", "muted")
            item.setWordWrap(False)
            item.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            self.telemetry.addWidget(item)
            self.readings[key] = item
        results = QHBoxLayout()
        self.replay = button(results, "Открыть запись…", self.open_replay, "quiet")
        self.open_results = button(results, "Папка записей", self.show_results, "quiet")
        self.telemetry.addLayout(results)
        self.session.measurement.connect(self._frame)
        self.session.state.connect(self._state)
        self._buttons(False)
        self._clear_data()

    def open_replay(self):
        if not self.session.active:
            from .fleet_replay import open_replay
            initial = self.folder
            if self.last_recording and self.last_recording.is_file() and not self.last_recording.is_symlink():
                initial = self.last_recording
            open_replay(self, initial)

    def show_results(self):
        try:
            self.folder.mkdir(parents=True, mode=0o700, exist_ok=True)
            if QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.folder))):
                return
        except OSError:
            pass
        self.hint.setText(f"Место сохранения занятий — {self.folder}")

    def _source(self):
        self.values["Источник"].setText(self.transport.currentText())

    def _buttons(self, active):
        for ctrl in (self.start_button, self.models, self.transport, self.replay):
            ctrl.setEnabled(not active)
        self.restore.setEnabled(not active and self.manifest != LESSON / "fleet_models.json")
        self.stop_button.setEnabled(active and not self.session.stopping)
        self.pause.setEnabled(active and not self.session.stopping and self.session.stream.sequence > 0)
        self.pause.setText("Продолжить" if self.session.paused else "Пауза")

    def edit_models(self):
        from .fleet_editor import edit_catalog
        chosen = edit_catalog(self, self.manifest, self.folder.parent / "models")
        if chosen is not None:
            self.manifest = chosen
            self.values["Платформа"].setText("Свой набор")
            self.hint.setText(f"Выбран набор {chosen.name}. Перед стартом проверим его в симуляторе.")
            self._buttons(False)

    def reset_models(self):
        self.manifest = LESSON / "fleet_models.json"
        self.values["Платформа"].setText("БПЛА · НРТК · БЭК")
        self.hint.setText("Восстановлены три стандартные модели.")
        self._buttons(False)

    def start(self):
        self.session.start(self.manifest, self.folder, self.transport.currentData())

    def _clear_data(self):
        self.plot.clear()
        self.availability = {}
        self.values["Данные"].setText("Нет показаний")
        for key, item in self.readings.items():
            item.setText(TYPES[key][0] + "   ·   нет данных")
            item.setToolTip("")
            item.setStyleSheet("")

    def _state(self, state, message):
        if state in {"starting", "error", "idle"}:
            self.last_recording = None
        if state == "idle":
            stream = self.session.stream
            # Only the local controller's UUID determines the suggested basename.
            if stream.ended and stream.sequence and re.fullmatch(r"[a-f0-9]{32}", stream.session):
                candidate = self.folder / f"harbor-{stream.session}.jsonl"
                if candidate.is_file() and not candidate.is_symlink():
                    self.last_recording = candidate
                    message += f" · Запись: {candidate.name}"
                else:
                    message += " · Файл записи не найден в папке занятий"
        self._buttons(self.session.active)
        self.status.setText({"starting": "Запуск", "live": "Поступают данные", "stopping": "Завершение",
                             "paused": "Пауза", "idle": "Остановлена", "error": "Ошибка"}[state])
        self.start_button.setText("Повторить запуск" if state == "error" else "Запустить 3D")
        self.hint.setText(message if state != "live" else
                          "3D-вид в окне Gazebo. Вращайте график мышью, меняйте масштаб колесом.")
        self.status.setToolTip(self.session.diagnostics)
        self.live_changed.emit(state in {"live", "paused"})
        if state not in {"live", "paused"}:
            self._clear_data()
        elif state == "live" and self.availability:
            self._availability_hint()
        self._log(state, message)

    def _log(self, state, message):
        event = QStandardItem(datetime.now(timezone.utc).strftime("%H:%M:%S") + "  " + message)
        event.setToolTip(message)
        event.setData(state, Qt.ItemDataRole.UserRole)
        self.journal.appendRow(event)
        if self.journal.rowCount() > 150:
            self.journal.removeRow(0)

    def _availability_hint(self):
        gaps = [TYPES[k][0] for k, status in self.availability.items() if status != "valid"]
        if gaps:
            count = len(self.availability)
            self.status.setText(f"Доступно {count - len(gaps)} из {count}")
            self.hint.setText(f"Нет свежих данных для {', '.join(gaps)}. На траектории останется разрыв.")
        else:
            self.status.setText("Поступают данные")
            self.hint.setText("3D-вид в окне Gazebo. Вращайте график мышью, меняйте масштаб колесом.")

    def _frame(self, event):
        self.values["Данные"].setText(f"{event['sim_time_s']:.2f} с  ·  № {event['sequence']}")
        names = []
        changed = False
        for v in event["vehicles"]:
            key = v["id"]
            self.plot.append(v)
            title = TYPES[key][0]
            names.append(title)
            status = v.get("status", "valid")
            label = self.readings[key]
            if status == "valid":
                metric = {"uav": "Высота", "ugv": "Поворот", "usv": "Поле X"}[key]
                text = f"{title}   ·   {v['speed_mps']:.2f} м/с   ·   {metric} {v['value']:.2f} {v['unit']}"
                tip = f"{v['name']}\nXYZ  {v['x_m']:.2f}  {v['y_m']:.2f}  {v['z_m']:.2f} м"
            elif status == "stale":
                text = f"{title}   ·   данные устарели   ·   замер в {v['observed_at_s']:.2f} с"
                tip = f"{v['name']}\nПоследняя полная пара в {v['observed_at_s']:.2f} с времени мира"
            else:
                text = f"{title}   ·   нет измерений"
                tip = f"{v['name']}\nВ этом занятии ещё нет полной пары показаний"
            label.setText(text)
            label.setToolTip(tip)
            previous = self.availability.get(key)
            if previous != status:
                changed = True
                self.availability[key] = status
                label.setStyleSheet("" if status == "valid" else "color: #f3be65")
                if previous is not None or status != "valid":
                    message = {"valid": "данные поступают", "missing": "нет измерений",
                               "stale": "данные устарели"}[status]
                    self._log(status, f"{title} · {message}")
        if changed:
            self._availability_hint()
        self.values["Платформа"].setText(" · ".join(names))
        self.plot.update()
