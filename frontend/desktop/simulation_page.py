"""Presentation for the optional, local training scene."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QVBoxLayout, QWidget


class SimulationPage(QWidget):
    states = {
        "unavailable": ("Среда недоступна", "Запуск учебной сцены пока не подключён · #104"),
        "loading": ("Загружается", "Ожидаем сведения о состоянии учебной среды."),
        "empty": ("Нет данных", "Учебная среда ещё не передала данные сцены."),
        "error": ("Ошибка", "Не удалось получить состояние учебной среды."),
    }

    def __init__(self):
        super().__init__()
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        scene, stage = self._card("Учебная сцена")
        stage.addStretch()
        self.message = self._label("", "inspectorTitle")
        self.detail = self._label("", "muted")
        for label in (self.message, self.detail):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            stage.addWidget(label)
        stage.addStretch()
        layout.addWidget(scene, 0, 0)
        inspector, state = self._card("Состояние")
        inspector.setMinimumWidth(225)
        for title, value in (("Источник", "Локальная учебная среда"), ("Сцена", None),
                             ("Gazebo / ROS 2", "Интеграция ожидается"), ("Режим", "Наблюдение")):
            state.addWidget(self._label(title, "muted"))
            label = self._label(value or "", "section")
            state.addWidget(label)
            if value is None:
                self.status = label
            state.addSpacing(10)
        state.addStretch()
        layout.addWidget(inspector, 0, 1)
        for column, title in enumerate(("Телеметрия", "Журнал событий")):
            panel, content = self._card(title)
            content.addWidget(self._label("Данные учебной сессии пока не поступали.", "muted"))
            layout.addWidget(panel, 1, column)
        layout.setColumnStretch(0, 3)
        layout.setColumnStretch(1, 1)
        layout.setRowStretch(0, 1)
        self.show_state("unavailable")

    @staticmethod
    def _label(value, style):
        label = QLabel(value, objectName=style)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        return label

    @classmethod
    def _card(cls, title):
        frame = QFrame(objectName="surface")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.addWidget(cls._label(title, "section"))
        return frame, layout

    def show_state(self, state, detail=None):
        title, default = self.states[state]
        self.status.setText(title)
        self.message.setText(title)
        self.detail.setText(default if detail is None else detail)
