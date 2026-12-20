"""Optional host for the existing offline React recordings panel."""
from pathlib import Path
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QStackedLayout, QVBoxLayout, QWidget


def recordings_dist():
    root = Path(sys._MEIPASS) if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[2]
    return root / 'frontend' / 'web' / 'dist'


def prepare_webengine():
    """Register the local scheme before QApplication when the panel is installed."""
    if not (recordings_dist() / 'index.html').is_file():
        return
    try:
        from .recordings_webengine import register_panel_scheme
        register_panel_scheme()
    except (ImportError, OSError, RuntimeError):
        # The panel reports the unavailable engine on first use.
        return


class RecordingsPanel(QFrame):
    def __init__(self, *, replay=None):
        super().__init__(objectName='surface')
        self._view = None
        self._section = 'recordings'
        self._loaded = False
        self._startup = QTimer(self, singleShot=True, interval=15000)
        self._startup.timeout.connect(self._load_failed)
        container = QVBoxLayout(self)
        container.setContentsMargins(0, 0, 0, 0)
        self.replay = QPushButton("Открыть запись гавани…", objectName="openHarborReplay")
        self.replay.setToolTip("Выбрать локальный журнал JSONL и воспроизвести без ROS 2 и Gazebo")
        self._can_replay = replay is not None
        if self._can_replay:
            self.replay.clicked.connect(lambda: replay(self))
        self.replay.hide()
        container.addWidget(self.replay, alignment=Qt.AlignmentFlag.AlignLeft)
        self._pages = QStackedLayout()
        container.addLayout(self._pages, 1)
        self._notice = QWidget()
        layout = QVBoxLayout(self._notice)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addStretch()
        self._status = QLabel(objectName='inspectorTitle')
        self._detail = QLabel(objectName='muted')
        for label in (self._status, self._detail):
            label.setWordWrap(True)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(label)
        self._retry = QPushButton('Повторить загрузку')
        self._retry.clicked.connect(self._open_panel)
        layout.addWidget(self._retry, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()
        self._pages.addWidget(self._notice)

    def show_section(self, section):
        self._section = section
        self.replay.setVisible(section == 'recordings' and self._can_replay)
        if self._view is None:
            self._open_panel()
        elif self._loaded:
            self._navigate()

    def _show_notice(self, title, detail='', *, retry=False):
        self._status.setText(title)
        self._detail.setText(detail)
        self._retry.setVisible(retry)
        self._pages.setCurrentWidget(self._notice)

    def _open_panel(self):
        from PySide6.QtWidgets import QApplication

        self.release()
        dist = recordings_dist()
        if not (dist / 'index.html').is_file():
            self._show_notice('Панель записей недоступна', 'В комплекте Desktop отсутствует сборка панели записей.')
            return
        try:
            from .recordings_webengine import create_view, workspace_url, workspace_scheme_ready
            if not workspace_scheme_ready():
                raise RuntimeError('Qt WebEngine scheme is unavailable')
            self._view = create_view(dist, QApplication.instance(), parent=self)
        except (ImportError, OSError, RuntimeError, ValueError):
            self._show_notice('Панель записей недоступна', 'Не удалось инициализировать Qt WebEngine или ресурсы панели.')
            return
        self._pages.addWidget(self._view)
        self._view.loadFinished.connect(self._load_finished)
        self._view.page().renderProcessTerminated.connect(self._render_failed)
        self._show_notice('Загружаем учебные записи')
        self._startup.start()
        self._view.load(workspace_url(self._section))

    def _navigate(self):
        from .recordings_webengine import workspace_url

        target = workspace_url(self._section).fragment()
        self._view.page().runJavaScript(f"window.location.hash = {target!r};")

    def _load_finished(self, ok):
        if self.sender() is not self._view or not self._startup.isActive():
            return
        if not ok:
            self._load_failed()
            return
        # A local index can load successfully while its React module is absent.
        # Wait for the shell, including valid loading, empty and error states.
        self._check_shell(self._view)

    def _check_shell(self, view):
        if view is not self._view or not self._startup.isActive():
            return

        def checked(ready):
            if view is not self._view or not self._startup.isActive():
                return
            if not ready:
                QTimer.singleShot(100, view, lambda: self._check_shell(view))
                return
            self._startup.stop()
            self._loaded = True
            self._pages.setCurrentWidget(view)
            self._navigate()

        view.page().runJavaScript("Boolean(document.querySelector('#root > .workspace-panel'))", checked)

    def _render_failed(self, _status, _exit_code):
        if self._view is not None and self.sender() is self._view.page():
            self._load_failed()

    def _load_failed(self):
        self._startup.stop()
        self._loaded = False
        self._show_notice('Не удалось открыть панель записей', 'Проверьте файлы локальной панели и повторите загрузку.', retry=True)

    def release(self):
        self._startup.stop()
        if self._view is not None:
            self._pages.removeWidget(self._view)
            self._view.hide()
            self._view.deleteLater()
            self._view = None
        self._loaded = False


def smoke_recordings(window, result):
    """Check that the packaged work area renders the bundled report catalog."""
    window._select_subpanel('reports')
    panel = window.recordings_page
    timer = QTimer(window)
    timer.setSingleShot(True)

    def finish(ok):
        timer.stop()
        result[0] = 0 if ok else 1
        if ok:
            print('Workspace recordings smoke passed: embedded React and local report catalog.', flush=True)
        else:
            print(f'Workspace recordings smoke failed: {panel._status.text()}', file=sys.stderr, flush=True)
        window.close()

    def check(value):
        if not window._closing:
            if value:
                finish(True)
            else:
                QTimer.singleShot(100, poll)

    def poll():
        if window._closing:
            return
        if panel._view is None:
            finish(False)
        elif panel._loaded:
            panel._view.page().runJavaScript(
                "Boolean(document.querySelector('.workspace-panel .report select option'))", check,
            )
        else:
            QTimer.singleShot(100, poll)

    timer.timeout.connect(lambda: finish(False))
    timer.start(15000)
    poll()
