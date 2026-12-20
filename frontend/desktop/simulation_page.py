"""Presentation for the optional, local training scene."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QStandardItemModel
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QListView, QPushButton, QSizePolicy,
    QVBoxLayout, QWidget,
)


class SceneLayout(QWidget):
    """The lesson picker and live view share the same inspection and telemetry zones."""

    def __init__(self, parent=None, *, journal=None):
        super().__init__(parent)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(16)
        self.scene, self.stage = self._card("Учебная сцена · Gazebo", canvas=True)
        grid.addWidget(self.scene, 0, 0)
        self.inspector, state = self._card("Состояние")
        self.inspector.setMinimumWidth(204)
        self.values = {}
        for title, value in (("Источник", "Gazebo Harmonic"), ("Платформа", "Учебный маятник"),
                             ("Данные", "Нет показаний"), ("Сессия", "Остановлена")):
            state.addStretch()
            state.addWidget(self._label(title, "muted"))
            self.values[title] = self._label(value, "sceneValue")
            state.addWidget(self.values[title])
        state.addStretch()
        grid.addWidget(self.inspector, 0, 1)
        self.footer, footer = self._card("Телеметрия и журнал событий")
        self.journal = QStandardItemModel(self) if journal is None else journal
        self.telemetry = QVBoxLayout()
        self.telemetry.setSpacing(4)
        journal_column = QVBoxLayout()
        journal_column.setSpacing(4)
        journal_column.addWidget(self._label("События занятия · UTC", "muted"))
        empty = self._label("Событий пока нет.", "muted")
        journal_column.addWidget(empty)
        self.journal_view = QListView(objectName="lessonJournal")
        self.journal_view.setAccessibleName("Журнал событий занятия Gazebo")
        self.journal_view.setEditTriggers(QListView.EditTrigger.NoEditTriggers)
        self.journal_view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.journal_view.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.journal_view.setModel(self.journal)
        journal_column.addWidget(self.journal_view, 1)

        def display_events():
            has_events = self.journal.rowCount() > 0
            empty.setVisible(not has_events)
            self.journal_view.setVisible(has_events)
            if has_events:
                self.journal_view.scrollToBottom()

        self.journal.rowsInserted.connect(display_events)
        display_events()
        footer_body = QHBoxLayout()
        footer_body.setSpacing(16)
        footer_body.addLayout(self.telemetry, 3)
        footer_body.addLayout(journal_column, 2)
        footer.addLayout(footer_body, 1)
        grid.addWidget(self.footer, 1, 0, 1, 2)
        grid.setColumnStretch(0, 181)
        grid.setColumnStretch(1, 69)
        grid.setRowStretch(0, 158)
        grid.setRowStretch(1, 52)

    @staticmethod
    def _label(value, style):
        label = QLabel(value, objectName=style)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        return label

    @classmethod
    def _card(cls, title, *, canvas=False):
        frame = QFrame(objectName="sceneCanvas" if canvas else "surface")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(8)
        layout.addWidget(cls._label(title, "sceneTitle"))
        return frame, layout


class SimulationPage(SceneLayout):
    states = {
        "idle": ("Учебная гавань", "Три модели, датчики и запись занятия. Интерактивный мир откроется в Gazebo.\nДля запуска нужны Ubuntu 24.04, Gazebo Harmonic и ROS 2 Jazzy."),
        "unavailable": ("Среда недоступна", "Проверьте установку Gazebo и Backend на Linux."),
        "loading": ("Загружается", "Ожидаем сведения о состоянии учебной среды."),
        "empty": ("Нет данных", "Учебная среда ещё не передала данные сцены."),
        "error": ("Ошибка", "Не удалось получить состояние учебной среды."),
    }

    def __init__(self):
        super().__init__()
        self.stage.addStretch()
        self.message = self._label("", "heading")
        self.detail = self._label("", "muted")
        for label in (self.message, self.detail):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.stage.addWidget(label)
        self.values["Платформа"].setText("БПЛА · НРТК · БЭК")
        self.fleet_button = QPushButton("Гавань · 3D", objectName="primary")
        self.stage.addWidget(self.fleet_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.lesson_button = QPushButton("Маятник · 2D")
        self.stage.addWidget(self.lesson_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.stage.addStretch()
        self.status = self.values["Сессия"]
        self.telemetry.addWidget(self._label("Выберите сцену. Показания и время появятся после запуска.", "muted"))
        self.telemetry.addStretch()
        self.show_state("idle")

    def show_state(self, state, detail=None):
        title, default = self.states[state]
        self.status.setText("Остановлена" if state == "idle" else title)
        self.message.setText(title)
        self.detail.setText(default if detail is None else detail)
