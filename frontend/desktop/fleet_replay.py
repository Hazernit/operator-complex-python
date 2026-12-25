"""Local read-only player for harbor observations. No runtime or simulator startup."""
from __future__ import annotations

from bisect import bisect_right
from pathlib import Path
from time import monotonic

from PySide6.QtCore import QObject, QPointF, QRunnable, QStandardPaths, Qt, QThreadPool, QTimer, Signal, Slot
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QSizePolicy, QSlider, QVBoxLayout, QWidget,
)

from .design import COLORS, STYLE
from operator_stub.fleet_session import TYPES
from operator_stub.lesson_recording import Lesson, read_lesson

SENSORS = {"uav": "Высотомер", "ugv": "Угловая скорость Z", "usv": "Магнитное поле X"}


def lesson_folder() -> Path:
    location = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    return (Path(location) if location else Path.home() / "OperatorComplex") / "lessons"


def replay_folder() -> Path:
    desktop = lesson_folder()
    return desktop if desktop.is_dir() else Path.home() / "OperatorComplex" / "lessons"


def _fmt(number):
    return "—" if number is None else f"{number:.3f}".replace(".", ",")


def _label(text="", name=""):
    widget = QLabel(text, objectName=name)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    return widget


class _Result(QObject):
    loaded = Signal(object)
    error = Signal(str)


class _Load(QRunnable):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.result = _Result()

    def run(self):
        try:
            lesson = read_lesson(self.path)
        except ValueError as exc:
            self.result.error.emit(str(exc))
        except OSError:
            self.result.error.emit("Не удалось прочитать файл. Проверьте путь и права доступа.")
        else:
            self.result.loaded.emit(lesson)


class _Graph(QWidget):
    """Samples in simulation time. Never interpolate across unavailable observations."""
    def __init__(self):
        super().__init__()
        self.setMinimumSize(250, 125)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.times = ()
        self.index = 0

    def series(self, times, values, title, color):
        self.times, self.values = times, values
        self.title, self.color = title, QColor(color)
        self.setAccessibleName(title)
        numbers = [v for v in values if v is not None]
        self.bounds = (min(numbers), max(numbers)) if numbers else None
        # A sub-millimetre variation must not fill a whole plot at 3-decimal precision.
        if self.bounds and self.bounds[1] - self.bounds[0] < 0.002:
            midpoint = sum(self.bounds) / 2
            self.bounds = (midpoint - 0.001, midpoint + 0.001)
        self._geometry = None
        self.update()

    def _x(self, t):
        first, last = self.times[0], self.times[-1]
        fraction = (t - first) / (last - first) if last > first else 0.5
        return self.left + (self.width()-18-self.left) * fraction

    def _y(self, v):
        low, high = self.bounds
        fraction = (v - low) / (high - low) if high > low else 0.5
        return self.height()-34-(self.height()-80)*fraction

    def _prepare(self):
        self.left = max(self.fontMetrics().horizontalAdvance(_fmt(v)) for v in self.bounds) + 22
        self.path = QPainterPath()
        self.singles = []
        previous = None
        for i, v in enumerate(self.values):
            if v is not None:
                point = QPointF(self._x(self.times[i]), self._y(v))
                if previous is None:
                    self.path.moveTo(point)
                    if i == len(self.values)-1 or self.values[i+1] is None:
                        self.singles.append(point)
                else:
                    self.path.lineTo(point)
            previous = v
        self._geometry = self.size()

    def paintEvent(self, _event):
        if not self.times:
            return
        painter = QPainter(self)
        try:
            painter.fillRect(self.rect(), QColor(COLORS["surface"]))
            painter.setPen(self.color)
            painter.drawText(14, 23, self.title)
            if self.bounds is None:
                painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Нет измерений")
                return
            if self._geometry != self.size():
                self._prepare()
            for v in sorted(set(self.bounds)):
                y = round(self._y(v))
                painter.setPen(QColor(COLORS["neutral"]))
                painter.drawText(10, y+4, _fmt(v))
                painter.setPen(QColor(COLORS["line"]))
                painter.drawLine(self.left, y, self.width()-18, y)
            painter.setPen(QColor(COLORS["neutral"]))
            start = _fmt(self.times[0]) + " с"
            finish = _fmt(self.times[-1]) + " с"
            painter.drawText(self.left, self.height()-9, start)
            if len(self.times) > 1:
                painter.drawText(self.width()-self.fontMetrics().horizontalAdvance(finish)-12,
                                 self.height()-9, finish)
            x = self._x(self.times[self.index])
            painter.setPen(QPen(QColor(COLORS["control"]), 1, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(x, 32), QPointF(x, self.height()-25))
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(self.color, 2))
            painter.drawPath(self.path)
            painter.setBrush(self.color)
            for pt in self.singles:
                painter.drawEllipse(pt, 2, 2)
            value = self.values[self.index]
            if value is not None:
                painter.drawEllipse(QPointF(x, self._y(value)), 4.5, 4.5)
        finally:
            painter.end()


class ReplayDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent, objectName="workspace")
        self.setWindowTitle("Учебная гавань · Просмотр записи")
        self.setStyleSheet(STYLE)
        self.resize(930, 510)
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self._tick)
        self.lesson = None
        self.folder = replay_folder()
        outer = QVBoxLayout(self)
        outer.setSpacing(12)
        outer.setContentsMargins(20, 16, 20, 16)
        heading = QHBoxLayout()
        heading.addWidget(_label("Запись занятия", "sceneTitle"))
        heading.addWidget(_label("ОФЛАЙН", "badge"))
        heading.addStretch()
        self.choose = QPushButton("Открыть другую…")
        self.choose.clicked.connect(self._browse)
        heading.addWidget(self.choose)
        outer.addLayout(heading)
        self.message = _label()
        self.message.setWordWrap(True)
        self.message.setAccessibleName("Результат проверки записи")
        outer.addWidget(self.message)
        self.content = QWidget()
        outer.addWidget(self.content, 1)
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.info = _label(name="muted")
        self.info.setWordWrap(True)
        self.info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.info)
        row = QHBoxLayout()
        self.models = QComboBox()
        self.models.setAccessibleName("Модель")
        self.models.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.models.currentIndexChanged.connect(self._series)
        row.addWidget(self.models, 1)
        self.state = _label()
        row.addWidget(self.state)
        layout.addLayout(row)
        metrics = QFrame(objectName="surface")
        grid = QGridLayout(metrics)
        self.metrics = []
        for i, title in enumerate(("X, м", "Y, м", "Z, м", "Скорость, м/с", "Путь, м", "Датчик")):
            caption = _label(title, "muted")
            value = _label("—", "sceneValue")
            grid.addWidget(caption, 0, i)
            grid.addWidget(value, 1, i)
            grid.setColumnStretch(i, 1)
            self.metrics.append((caption, value))
        metrics.setToolTip("Путь — сумма расстояний по соседним полным измерениям в трёх координатах.")
        layout.addWidget(metrics)
        graphs = QHBoxLayout()
        self.sensor = _Graph()
        self.speed = _Graph()
        graphs.addWidget(self.sensor)
        graphs.addWidget(self.speed)
        layout.addLayout(graphs, 1)
        self.scrub = QSlider(Qt.Orientation.Horizontal)
        self.scrub.setAccessibleName("Кадр записи")
        self.scrub.valueChanged.connect(self._seek)
        self.scrub.sliderPressed.connect(self._pause)
        layout.addWidget(self.scrub)
        controls = QHBoxLayout()
        self.play = QPushButton("Воспроизвести", objectName="primary")
        self.play.clicked.connect(self._toggle)
        self.back = QPushButton("Назад")
        self.back.clicked.connect(lambda: self.scrub.setValue(self.scrub.value()-1))
        self.next = QPushButton("Вперёд")
        self.next.clicked.connect(lambda: self.scrub.setValue(self.scrub.value()+1))
        self.rate = QComboBox()
        self.rate.setAccessibleName("Скорость воспроизведения")
        for value in (0.25, 0.5, 1, 2, 4):
            self.rate.addItem(str(value).replace(".", ",") + "×", value)
        self.rate.setCurrentIndex(2)
        self.rate.currentIndexChanged.connect(self._rate_changed)
        self.time = _label()
        for widget in (self.play, self.back, self.next, self.rate):
            controls.addWidget(widget)
        controls.addStretch()
        controls.addWidget(self.time)
        layout.addLayout(controls)
        self.content.hide()
        foot = QHBoxLayout()
        note = _label("Показаны данные симуляции. Пропуски не соединяются. ROS 2 и Gazebo не запускаются.", "muted")
        note.setWordWrap(True)
        foot.addWidget(note, 1)
        close = QPushButton("Закрыть")
        close.clicked.connect(self.reject)
        foot.addWidget(close)
        outer.addLayout(foot)
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)

    def _browse(self):
        self._pause()
        path = _choose(self, self.folder)
        if path:
            self.load(path)

    def load(self, path: Path):
        if not self.choose.isEnabled():
            return
        self._pause()
        self.folder = path.parent
        self.choose.setEnabled(False)
        self.content.setEnabled(False)
        self.message.setText("Проверяем журнал занятия…")
        self.task = _Load(path)
        self.task.result.loaded.connect(self._loaded, Qt.ConnectionType.QueuedConnection)
        self.task.result.error.connect(self._failed, Qt.ConnectionType.QueuedConnection)
        QThreadPool.globalInstance().start(self.task)

    @Slot(str)
    def _failed(self, reason):
        self.choose.setEnabled(True)
        self.content.setEnabled(True)
        previous = " На экране осталась предыдущая запись." if self.lesson else ""
        self.message.setText("Файл не открыт. " + reason + previous)

    @Slot(object)
    def _loaded(self, lesson: Lesson):
        self.lesson = lesson
        self.choose.setEnabled(True)
        self.content.setEnabled(True)
        self.content.show()
        self.message.setText(lesson.summary)
        source = "ROS 2" if lesson.transport == "ros2" else "Gazebo Transport"
        self.info.setText(f"{source}  ·  Длительность {_fmt(lesson.times[-1]-lesson.times[0])} с  ·  "
                          f"SHA-256 {lesson.digest}")
        self.models.blockSignals(True)
        self.models.clear()
        for key, name in lesson.names.items():
            self.models.addItem(f"{TYPES[key][0]}  ·  {name}", key)
        self.models.blockSignals(False)
        self.scrub.blockSignals(True)
        self.scrub.setRange(0, len(lesson.times)-1)
        self.scrub.setValue(0)
        self.scrub.blockSignals(False)
        self.play.setEnabled(len(lesson.times) > 1)
        self._series()

    def _series(self):
        key = self.models.currentData()
        if not key:
            return
        track = self.lesson.tracks[key]
        unit = TYPES[key][2]
        self.metrics[-1][0].setText("Датчик, " + unit)
        self.sensor.series(self.lesson.times, [p.value for p in track], SENSORS[key]+", "+unit, COLORS["accent"])
        self.speed.series(self.lesson.times, [p.speed for p in track], "Скорость, м/с", COLORS["drone"])
        self._render()

    def _render(self):
        index = self.scrub.value()
        times = self.lesson.times
        sample = self.lesson.tracks[self.models.currentData()][index]
        self.back.setEnabled(index > 0)
        self.next.setEnabled(index+1 < len(times))
        self.time.setText(f"Кадр {index+1} из {len(times)}  ·  {_fmt(times[index])} с")
        if sample.status == "valid":
            state = "Измерение получено"
        elif sample.status == "missing":
            state = "Нет измерения с начала занятия"
        else:
            state = f"Устарело  ·  Последнее измерение {_fmt(sample.observed)} с"
        self.state.setText(state)
        color = "success" if sample.status == "valid" else "warning"
        self.state.setStyleSheet(f"color: {COLORS[color]}")
        distance = sample.distance if sample.xyz else None
        values = (*(sample.xyz or (None, None, None)), sample.speed, distance, sample.value)
        for (caption, label), value in zip(self.metrics, values):
            label.setText(_fmt(value))
            label.setAccessibleName(caption.text() + " " + label.text())
        for graph in (self.sensor, self.speed):
            graph.index = index
            graph.update()

    def _seek(self):
        self._pause()
        self._render()

    def _pause(self):
        self.timer.stop()
        self.play.setText("Воспроизвести")

    def _toggle(self):
        if self.timer.isActive():
            self._pause()
            return
        if self.scrub.value() == self.scrub.maximum():
            self.scrub.setValue(0)
        self.play.setText("Пауза")
        self._start()

    def _rate_changed(self):
        if self.timer.isActive():
            self._start()

    def _start(self):
        self.base = self.lesson.times[self.scrub.value()]
        self.started = monotonic()
        self._tick()

    def _tick(self):
        times = self.lesson.times
        clock = self.base + (monotonic()-self.started)*self.rate.currentData()
        index = bisect_right(times, clock)-1
        self.scrub.blockSignals(True)
        self.scrub.setValue(index)
        self.scrub.blockSignals(False)
        self._render()
        if index+1 == len(times):
            self._pause()
        else:
            self.timer.start(max(1, min(60000, round(1000*(times[index+1]-clock)/self.rate.currentData()))))

    def done(self, result):
        self._pause()
        super().done(result)


def _choose(parent, folder):
    name, _ = QFileDialog.getOpenFileName(parent, "Выберите запись учебной гавани", str(folder),
                                          "Журналы занятий (*.jsonl)")
    return Path(name) if name else None


def open_replay(parent, initial: Path | None = None):
    """A user selection is the only file input. Do not follow result_path in the journal."""
    folder = initial or replay_folder()
    path = _choose(parent, folder)
    if path:
        dialog = ReplayDialog(parent)
        dialog.load(path)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()
