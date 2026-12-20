"""Native desktop workspace composition, separate from application commands."""
from __future__ import annotations

from collections import defaultdict, deque
from pathlib import Path
import time

from PySide6.QtCore import QByteArray, QEasingCurve, QPointF, QPropertyAnimation, QSignalBlocker, QSize, Qt
from PySide6.QtGui import QAction, QFont, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFrame,
    QGraphicsOpacityEffect, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMenu, QProgressBar, QPushButton,
    QScrollArea, QSlider, QSplitter, QStackedWidget, QTabWidget, QTableWidget, QTextEdit,
    QVBoxLayout, QWidget,
)
from .design import COLORS, FleetCardWidget, MOTION, PlatformDelegate, Sparkline, icon
from .map_widget import MapWidget
from operator_stub.models import MISSION_RUNNING, Point
from .panels import RecordingsPanel, SimulationPage, WrappingRow
from .presentation import metric_value, mode_text, warnings_for


SECTIONS = {
    'desktop': ('Рабочий стол', 'map'),
    'control': ('Управление', 'route'),
    'fleet_map': ('Общая карта', 'map'),
    'simulation': ('3D-симуляция', 'ground'),
    'telemetry': ('Телеметрия', 'chart'),
    'sensors': ('Датчики', 'sensor'),
    'history': ('История', 'log'),
    'analytics': ('Аналитика', 'chart'),
    'settings': ('Настройки', 'settings'),
}
NATIVE_SECTION = {
    'map': 'desktop', 'fleet_map': 'fleet_map', 'telemetry': 'telemetry',
    'sensors': 'sensors', 'events': 'history', 'camera': 'desktop', 'details': 'desktop',
}


def text(value, name=None, wrap=False):
    w=QLabel(value);w.setTextFormat(Qt.TextFormat.PlainText);w.setWordWrap(wrap)
    if name:w.setObjectName(name)
    return w


class MetricLabel(QLabel):
    """Reserve the full wrapped height even when the inspector is compressed."""

    def __init__(self, value, name):
        super().__init__(value)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setObjectName(name)
        self.setWordWrap(True)

    def fit_height(self):
        if self.width() > 0:
            height = self.heightForWidth(self.width())
            if height > 0 and height != self.minimumHeight():
                self.setMinimumHeight(height)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_height()


def action(caption, callback=None, name=None, symbol=None):
    w=QPushButton(caption)
    if name:w.setObjectName(name)
    if symbol:w.setIcon(icon(symbol))
    if callback:w.clicked.connect(callback)
    w.setCursor(Qt.CursorShape.PointingHandCursor)
    return w


def divider():
    return QFrame(objectName='divider')


class _PlatformList(QListWidget):
    def keyPressEvent(self, event):
        # Native item activation differs on macOS. Handle both Enter keys here
        # so only the platform list consumes them, never search or dialog fields.
        if (event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and event.modifiers() in (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.KeypadModifier)):
            item = self.currentItem()
            if item is not None and not item.isHidden() and not event.isAutoRepeat():
                self.itemActivated.emit(item)
            event.accept()
            return
        super().keyPressEvent(event)


class _SectionButton(QPushButton):
    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if not event.isAutoRepeat():
                self.click()
            event.accept()
        else:
            super().keyPressEvent(event)


class WorkspaceMixin:
    def _fit_inspector(self, height):
        compact = height < 540
        shell = self.inspector.layout()
        shell.setContentsMargins(14, 6 if compact else 14, 14, 5 if compact else 10)
        shell.setSpacing(4 if compact else 9)
        self.control_tabs.setMinimumHeight(92 if compact else 110)
        self.metric_grid.setVerticalSpacing(6 if compact else 11)

    def _build(self):
        self._reduced_motion=False
        self._last_sample=0.0
        self._speed_history=defaultdict(lambda:deque(maxlen=150))
        self._command_results={}
        self._workspace_mode='map'
        self._active_section = 'desktop'
        self._map_view_key = None
        self._map_views = {}
        self._history_panel = 'events'
        self._analytics_panel = 'overview'
        central=QWidget(objectName='workspace');self.setCentralWidget(central)
        shell = QVBoxLayout(central)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        self.workspace_header = QFrame(objectName='workspaceHeader')
        top = QHBoxLayout(self.workspace_header)
        top.setContentsMargins(24, 10, 20, 10)
        top.setSpacing(18)
        top.addWidget(text('OPERATOR COMPLEX', 'workspaceName'))
        self.section_title = text(SECTIONS['desktop'][0], 'sceneTitle')
        top.addWidget(self.section_title)
        top.addStretch()
        self.mode_status = text('Локальный режим', 'muted')
        top.addWidget(self.mode_status)
        self.overall_status=text('','muted');top.addWidget(self.overall_status)
        self.workspace_stop = action('Стоп демо', self._stop, 'stop')
        self.workspace_stop.setProperty('workspaceNavigation', True)
        self.workspace_stop.hide()
        top.addWidget(self.workspace_stop)
        full=action('',self._toggle_fullscreen,symbol='fullscreen');full.setToolTip('Полный экран · Ctrl+Shift+F');full.setAccessibleName('Переключить полноэкранный режим');full.setFixedSize(30,30);top.addWidget(full)
        shell.addWidget(self.workspace_header)
        root = QHBoxLayout()
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        shell.addLayout(root, 1)
        self.navigation_panel = self._build_navigation()
        root.addWidget(self.navigation_panel, 6)
        main = QWidget()
        outer = QVBoxLayout(main)
        outer.setContentsMargins(18, 14, 18, 12)
        outer.setSpacing(12)
        self.subnav = QWidget()
        subnav = QHBoxLayout(self.subnav)
        subnav.setContentsMargins(0, 0, 0, 0)
        self.subnav_buttons = {}
        for key, caption in (('events', 'События сеанса'), ('recordings', 'Записи'),
                             ('overview', 'Обзор записей'), ('reports', 'Отчёты'), ('about', 'О данных')):
            control = _SectionButton(caption, objectName='nav')
            control.clicked.connect(lambda checked=False, k=key: self._select_subpanel(k))
            control.setProperty('workspaceNavigation', True)
            control.setCheckable(True)
            self.subnav_buttons[key] = control
            subnav.addWidget(control)
        subnav.addStretch()
        self.subnav.hide()
        outer.addWidget(self.subnav)
        self.pages = QStackedWidget()
        outer.addWidget(self.pages, 1)
        self.native_page = QWidget()
        body = QHBoxLayout(self.native_page)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(12)
        self.platform_sidebar = self._build_sidebar()
        body.addWidget(self.platform_sidebar)
        native = QWidget()
        body.addWidget(native, 1)
        native_layout = QVBoxLayout(native)
        native_layout.setContentsMargins(0, 0, 0, 0)
        native_layout.setSpacing(9)
        heading=QHBoxLayout();title=QVBoxLayout();title.setSpacing(4)
        self.context_title=text('Обзор платформы','heading');title.addWidget(self.context_title)
        self.context_title.setWordWrap(True)
        self.profile_label=text('','muted',True);title.addWidget(self.profile_label)
        heading.addLayout(title, 1)
        self.context_mode=text('','badge');heading.addWidget(self.context_mode)
        native_layout.addLayout(heading)
        self.source_banner=text('','warning',True);native_layout.addWidget(self.source_banner)
        self.alert_summary=text('',wrap=True);self.alert_summary.setMinimumHeight(28)
        self.alert_summary.setMaximumHeight(55)
        native_layout.addWidget(self.alert_summary)
        self.view_buttons = {mode: self.section_buttons[NATIVE_SECTION[mode]]
                             for mode in ('map', 'telemetry', 'sensors', 'events')}
        camera = action('Камеры', lambda: self._set_workspace('camera'), 'nav', 'camera')
        camera.setProperty('workspaceNavigation', True)
        camera.setCheckable(True)
        self.view_buttons['camera'] = camera
        heading.addWidget(camera)
        extra=action('Ещё');menu=QMenu(extra)
        extra.setAccessibleName('Дополнительные разделы платформы')
        for caption,attr in [('Предупреждения','warning_table'),('Особенности платформы','profile_details'),('Подключение оборудования','integration_page')]:
            a=menu.addAction(caption);a.triggered.connect(lambda checked=False,n=attr:self._show_details(getattr(self,n)))
        self.live_action = menu.addAction('Учебная телеметрия API')
        self.live_action.triggered.connect(self._show_live_dashboard)
        extra.setMenu(menu);heading.addWidget(extra)
        self.main_splitter=QSplitter(Qt.Orientation.Horizontal);self.main_splitter.setChildrenCollapsible(False);self.main_splitter.setHandleWidth(8)
        self.splitter=QSplitter(Qt.Orientation.Vertical);self.splitter.setHandleWidth(7)
        self.map_page=self._build_map_page();self.splitter.addWidget(self.map_page)
        self.tabs=self._build_diagnostics();self.splitter.addWidget(self.tabs)
        self.splitter.setCollapsible(0,True);self.splitter.setCollapsible(1,True)
        self.splitter.setStretchFactor(0,3);self.splitter.setStretchFactor(1,2)
        self.tabs.hide()
        self.main_splitter.addWidget(self.splitter)
        self.inspector=self._build_inspector();self.main_splitter.addWidget(self.inspector)
        self.main_splitter.setStretchFactor(0,1);self.main_splitter.setStretchFactor(1,0);self.main_splitter.setSizes([850,288])
        native_layout.addWidget(self.main_splitter,1)
        foot=QHBoxLayout();self.platform_limitation=text('','muted',True);self.platform_limitation.setMaximumHeight(34)
        foot.addWidget(self.platform_limitation,1);native_layout.addLayout(foot)
        self.pages.addWidget(self.native_page)
        self.simulation_page = SimulationPage()
        self.pages.addWidget(self.simulation_page)
        self.simulation_page.fleet_button.clicked.connect(self._open_fleet)
        self.gazebo_lesson_button = self.simulation_page.lesson_button
        self.gazebo_lesson_button.clicked.connect(self._open_gazebo_lesson)
        self.settings_page = self._build_settings_page()
        self.pages.addWidget(self.settings_page)
        self.recordings_page = RecordingsPanel()
        self.pages.addWidget(self.recordings_page)
        root.addWidget(main, 19)
        self._fade_effect=QGraphicsOpacityEffect(self.splitter);self.splitter.setGraphicsEffect(self._fade_effect)
        self._fade=QPropertyAnimation(self._fade_effect,b'opacity',self);self._fade.setDuration(MOTION['context']);self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        shortcut=QAction(self);shortcut.setShortcut(QKeySequence('Ctrl+Shift+F'));shortcut.triggered.connect(self._toggle_fullscreen);self.addAction(shortcut)
        search=QAction(self);search.setShortcut(QKeySequence.StandardKey.Find);search.triggered.connect(self._focus_platform_search);self.addAction(search)
        navigation = QAction(self)
        navigation.setShortcut(QKeySequence('F6'))
        navigation.triggered.connect(lambda: self.section_buttons[self._active_section].setFocus())
        self.addAction(navigation)
        self.map.setFocus(Qt.FocusReason.OtherFocusReason)

    def _build_navigation(self):
        panel = QFrame(objectName='navigation')
        panel.setMinimumWidth(180)
        panel.setMaximumWidth(180)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 17, 12, 14)
        layout.setSpacing(5)
        self.section_buttons = {}
        for key, (caption, _) in SECTIONS.items():
            control = _SectionButton(caption, objectName='workspaceNav')
            control.setCheckable(True)
            control.setChecked(key == 'desktop')
            control.setProperty('workspaceNavigation', True)
            control.clicked.connect(lambda checked=False, section=key: self._set_section(section))
            self.section_buttons[key] = control
            layout.addWidget(control)
        layout.addStretch()
        layout.addWidget(divider())
        self.backend_status = text('Backend · нет связи', 'muted', True)
        self.gazebo_status = text('Gazebo · нет данных', 'muted', True)
        layout.addWidget(self.backend_status)
        layout.addWidget(self.gazebo_status)
        return panel

    def _focus_platform_search(self):
        if self.pages.currentWidget() is not self.native_page or self._active_section == 'control':
            self._set_section('desktop')
        self.platform_search.setFocus()

    def _build_sidebar(self):
        sidebar=QFrame(objectName='surface');sidebar.setMinimumWidth(214);sidebar.setMaximumWidth(234)
        side=QVBoxLayout(sidebar);side.setContentsMargins(12,12,12,10);side.setSpacing(5)
        caption=QHBoxLayout();caption.addWidget(text('ПЛАТФОРМЫ','section'));caption.addStretch();self.fleet_count=text('','sidebarNote');caption.addWidget(self.fleet_count);side.addLayout(caption)
        self.platform_search=QLineEdit();self.platform_search.setPlaceholderText('Найти платформу…');self.platform_search.setClearButtonEnabled(True);self.platform_search.setAccessibleName('Поиск платформ по имени, типу и идентификатору');self.platform_search.textChanged.connect(self._filter_platforms);side.addWidget(self.platform_search)
        self.platform_list=_PlatformList();self.platform_list.setItemDelegate(PlatformDelegate(self.platform_list));self.platform_list.setSpacing(0)
        self.platform_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.platform_list.setAccessibleName('Платформы комплекса')
        for platform_id,state in self.service.platforms.items():
            item=QListWidgetItem();item.setSizeHint(QSize(205,112));item.setData(Qt.ItemDataRole.UserRole,platform_id);self.platform_list.addItem(item)
            if platform_id==self.selected_id:self.platform_list.setCurrentItem(item)
        self.platform_list.setMinimumHeight(100)
        side.addWidget(self.platform_list,1)
        self.platform_list.currentItemChanged.connect(self._selection_changed)
        self.platform_list.itemClicked.connect(self._open_platform_card)
        self.platform_list.itemActivated.connect(self._open_platform_card)
        self.search_empty=text('Платформы не найдены','muted',True);self.search_empty.hide();side.addWidget(self.search_empty)
        self.fleet_card=FleetCardWidget(lambda:self._set_workspace('fleet_map'),self._select_platform_by_kind)
        side.addWidget(self.fleet_card)
        side.addWidget(divider())
        self.freshness=text('','sidebarNote',True);side.addWidget(self.freshness)
        side.addWidget(action('Подключить все демо',self._connect_all,'quiet','connect'))
        side.addWidget(action('Экспорт сеанса',self._export_session,'quiet','export'))
        reset = action('Сбросить демо', self._reset, 'quiet', 'reset')
        reset.setToolTip('Сбросить выбранное демо')
        side.addWidget(reset)
        return sidebar

    def _show_live_dashboard(self):
        from .dashboard_live import LiveDashboard
        if self._live_dashboard is None:
            self._live_dashboard = LiveDashboard(self)
        self._live_dashboard.showNormal()
        self._live_dashboard.raise_()
        self._live_dashboard.activateWindow()

    def _lesson_live(self, live):
        self.mode_status.setText('Телеметрия Gazebo' if live else 'Локальный режим')
        self.backend_status.setText('Backend · подключён' if live else 'Backend · нет связи')
        self.gazebo_status.setText('Gazebo · данные' if live else 'Gazebo · нет данных')
        for label in (self.backend_status, self.gazebo_status):
            label.setStyleSheet("color: " + COLORS['success'] if live else "")

    def _open_fleet(self):
        from .fleet_page import FleetPage

        if self._fleet_page is None:
            self._fleet_page = FleetPage(self._close_gazebo_lesson, self.simulation_page.journal)
            self._fleet_page.live_changed.connect(self._fleet_live)
            self.pages.addWidget(self._fleet_page)
        self._show_section('simulation', self._fleet_page)
        self._fleet_page.start_button.setFocus()

    def _fleet_live(self, live):
        if self.pages.currentWidget() is self._fleet_page:
            self._lesson_live(live)
            self.backend_status.setText('Канал · локальный' if live else 'Backend · нет связи')

    def _open_gazebo_lesson(self):
        from .gazebo_lesson import GazeboLessonPage

        self._release_manual()
        if self._gazebo_page is None:
            self._gazebo_page = GazeboLessonPage(self._close_gazebo_lesson, journal=self.simulation_page.journal)
            self._gazebo_page.live_changed.connect(self._lesson_live)
            self.pages.addWidget(self._gazebo_page)
        self._show_section('simulation', self._gazebo_page)
        self.statusBar().showMessage("Учебная сцена Gazebo · Dashboard v2")
        self._gazebo_page.launch_button.setFocus()

    def _close_gazebo_lesson(self):
        self._set_section('sensors' if self.selected_id in self._replays else 'desktop')
        self.section_buttons[self._active_section].setFocus()

    def _build_map_page(self):
        page=QFrame(objectName='surface');lay=QVBoxLayout(page);lay.setContentsMargins(0,0,0,0);lay.setSpacing(0)
        toolbar = WrappingRow()
        toolbar.row.setContentsMargins(14, 10, 12, 8)
        toolbar.row.setSpacing(7)
        tools = QHBoxLayout()
        tools.setSpacing(7)
        self.map_title = text('Локальная карта', 'section', True)
        map_context = QVBoxLayout()
        map_context.setSpacing(3)
        map_context.addWidget(self.map_title)
        toolbar.row.addLayout(map_context, 1)
        filters = QHBoxLayout()
        filters.setSpacing(12)
        self.kind_filters={}
        for kind in ('БПЛА','НРТК','БЭК'):
            cb=QCheckBox(kind);cb.setChecked(True);cb.hide()
            cb.toggled.connect(lambda checked,k=kind:self.map.set_kind_visible(k,checked))
            self.kind_filters[kind]=cb;filters.addWidget(cb)
        self.edit_checkbox=QCheckBox('Добавлять точки');self.edit_checkbox.setChecked(True);self.edit_checkbox.toggled.connect(self._edit_toggled);map_context.addWidget(self.edit_checkbox)
        self.map=MapWidget();self.map.embedded=True;self.map.setFocusPolicy(Qt.FocusPolicy.StrongFocus);self.map.setMinimumHeight(170);self.map.waypoint_requested.connect(self._add_waypoint);self.map.platform_selected.connect(self._select_platform)
        for caption,callback,tip,symbol in [ ('−',self.map.zoom_out,'Уменьшить масштаб',None),('+',self.map.zoom_in,'Увеличить масштаб',None),('',self.map.center_selected,'Центрировать платформу','center'),('Вписать',self.map.fit_map,'Показать всю рабочую область',None) ]:
            b=action(caption,callback,symbol=symbol);b.setToolTip(tip);b.setAccessibleName(tip)
            if caption != 'Вписать':
                b.setObjectName('mapTool')
                b.setFixedSize(29, 29)
            else:
                self.fit_map_button = b
            tools.addWidget(b)
        toolbar.row.addLayout(tools)
        lay.addWidget(toolbar)
        filters.addStretch()
        filters.insertSpacing(0, 14)
        lay.addLayout(filters)
        lay.addWidget(divider())
        lay.addWidget(self.map, 1)
        footer=QHBoxLayout();footer.setContentsMargins(13,5,13,9)
        self.map_units = text('X/Y · метры', 'muted', True)
        self.map_gestures = text('Колесо — масштаб · ПКМ — сдвиг', 'muted', True)
        self.map_gestures.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        footer.addWidget(self.map_units)
        footer.addWidget(self.map_gestures, 1)
        lay.addLayout(footer)
        return page

    def _build_inspector(self):
        inspector=QFrame(objectName='surface');inspector.setMinimumWidth(270);inspector.setMaximumWidth(330)
        outer_shell=QVBoxLayout(inspector);outer_shell.setContentsMargins(14,14,14,10);outer_shell.setSpacing(9)
        shell=outer_shell
        h=QHBoxLayout();h.setSpacing(6);self.metric_values={};self.metric_bars={}
        self.platform_title=text('','inspectorTitle');h.addWidget(self.platform_title,1)
        self.connection_button=action('',self._toggle_connection,symbol='connect');self.connection_button.setFixedSize(30,30);h.addWidget(self.connection_button);shell.addLayout(h)
        self.metric_values['connection']=text('','muted',True);shell.addWidget(self.metric_values['connection'])
        shell.addWidget(divider())
        metrics=QGridLayout();metrics.setHorizontalSpacing(14);metrics.setVerticalSpacing(11)
        for i,(key,caption) in enumerate([('battery','БАТАРЕЯ'),('link','СВЯЗЬ'),('speed','СКОРОСТЬ · М/С'),('position','ПОЗИЦИЯ · X / Y')]):
            cell=QFrame(objectName='metric');v=QVBoxLayout(cell);v.setContentsMargins(0,0,0,0);v.setSpacing(4);v.addWidget(MetricLabel(caption, 'metricCaption'))
            style = 'positionValue' if key == 'position' else 'metricValue'
            self.metric_values[key] = MetricLabel('—', style)
            v.addWidget(self.metric_values[key])
            if key in ('battery','link'):
                bar=QProgressBar();bar.setTextVisible(False);bar.setRange(0,100);bar.setFixedHeight(4);self.metric_bars[key]=bar;v.addWidget(bar)
            metrics.addWidget(cell,i//2,i%2)
        self.metric_grid = metrics
        metrics.setColumnStretch(0, 1)
        metrics.setColumnStretch(1, 1)
        shell.addLayout(metrics)
        self.speed_trace=Sparkline();self.speed_trace.setMaximumHeight(48);self.speed_trace.hide();shell.addWidget(self.speed_trace)
        # The header and route page carry mode/mission; retain shared labels for presentation contracts.
        self.metric_values['mode']=text('','muted');self.metric_values['mode'].hide()
        self.metric_values['mission']=text('','muted');self.metric_values['mission'].hide()
        shell.addWidget(divider())
        self.control_tabs=QTabWidget();self.control_tabs.setMinimumHeight(110)
        manual=QWidget(objectName='commandPage');ctl=QVBoxLayout(manual);ctl.setContentsMargins(0,10,0,3);ctl.setSpacing(9)
        self.manual_hint=text('','muted',True);ctl.addWidget(self.manual_hint)
        self.flight_box=QWidget();fl=QGridLayout(self.flight_box);fl.setContentsMargins(0,0,0,0);fl.setSpacing(6)
        self.altitude_button=action('',self._command_altitude);self.land_button=action('Посадка',lambda:self._mission_action('land'));fl.addWidget(self.altitude_button,0,0);fl.addWidget(self.land_button,0,1)
        self.altitude=QSlider(Qt.Orientation.Horizontal);self.altitude.setRange(self.service.MIN_ALTITUDE,self.service.MAX_ALTITUDE);self.altitude.setValue(self.service.TAKEOFF_ALTITUDE);self.altitude.setAccessibleName('Высота для взлёта и смены высоты, м');fl.addWidget(self.altitude,1,0,1,2)
        self.flight_info=text('','muted',True);fl.addWidget(self.flight_info,2,0,1,2);ctl.addWidget(self.flight_box)
        pad=QGridLayout();pad.setSpacing(6);self.direction_buttons=[]
        for caption,pos,velocity in [('↑',(0,1),(1,0)),('←',(1,0),(0,1)),('↓',(1,1),(-1,0)),('→',(1,2),(0,-1))]:
            key=action(caption,name='direction');key.setFixedHeight(37);key.setFocusPolicy(Qt.FocusPolicy.NoFocus);key.pressed.connect(lambda v=velocity:self._begin_manual(v));key.released.connect(self._release_manual);self.direction_buttons.append(key);pad.addWidget(key,*pos)
        ctl.addLayout(pad)
        power=QHBoxLayout();power.addWidget(text('Интенсивность','muted'));power.addStretch();self.power_label=text('40%','muted');power.addWidget(self.power_label);ctl.addLayout(power)
        self.power=QSlider(Qt.Orientation.Horizontal);self.power.setRange(10,100);self.power.setValue(40);self.power.valueChanged.connect(lambda v:self.power_label.setText(f'{v}%'));ctl.addWidget(self.power)
        self.keyboard_checkbox=QCheckBox('Клавиатура · WASD / стрелки');self.keyboard_checkbox.setChecked(True);self.keyboard_checkbox.setToolTip('W/Ц, S/Ы — ход. A/Ф, D/В — курс. Пробел / Esc — СТОП. Текстовые поля не перехватываются.');self.keyboard_checkbox.toggled.connect(lambda _:self._release_manual());ctl.addWidget(self.keyboard_checkbox);ctl.addStretch()
        self.control_tabs.addTab(self._scroll_page(manual),'Ручное')
        route=QWidget(objectName='commandPage');r=QVBoxLayout(route);r.setContentsMargins(0,10,0,3);r.setSpacing(9)
        self.route_info=text('','muted');r.addWidget(self.route_info)
        self.mission_progress=QProgressBar();self.mission_progress.setTextVisible(False);self.mission_progress.setFixedHeight(4);r.addWidget(self.mission_progress)
        rows=QHBoxLayout();self.start_button=action('Запустить',lambda:self._mission_action('start_mission'),'primary');self.pause_button=action('Пауза',self._pause_resume);rows.addWidget(self.start_button);rows.addWidget(self.pause_button);r.addLayout(rows)
        more=QHBoxLayout();self.cancel_button=action('Отменить',lambda:self._mission_action('cancel_mission'));self.clear_button=action('Очистить',self._clear_route);more.addWidget(self.cancel_button);more.addWidget(self.clear_button);r.addLayout(more)
        files=QHBoxLayout();self.load_route_button=action('Загрузить',self._load_route);self.save_route_button=action('Сохранить',self._save_route);files.addWidget(self.load_route_button);files.addWidget(self.save_route_button);r.addLayout(files)
        self.route_points=QListWidget();self.route_points.setMaximumHeight(115);self.route_points.setAccessibleName('Точки маршрута');r.addWidget(self.route_points)
        self.route_hint=text('Включите «Добавлять точки» и укажите их на карте. Одна точка — переход к цели.','muted',True);r.addWidget(self.route_hint);r.addStretch();self.control_tabs.addTab(self._scroll_page(route),'Маршрут')
        self.control_tabs.currentChanged.connect(self._control_context_changed);shell.addWidget(self.control_tabs,1)
        self.command_status=text('Ожидание команды','commandStatus',True);self.command_status.setMinimumHeight(34);self.command_status.setMaximumHeight(55);outer_shell.addWidget(self.command_status)
        self.stop_button=action('СТОП',self._stop,'stop','stop');self.stop_button.setToolTip('Остановка локальной модели. При просмотре TXT — пауза записи. Не аппаратная аварийная остановка.');outer_shell.addWidget(self.stop_button)
        outer_shell.addWidget(text('Пробел / Esc · остановка модели','muted'))
        return inspector

    def _build_diagnostics(self):
        tabs=QTabWidget();tabs.tabBar().hide();tabs.setMinimumHeight(100)
        self.telemetry=QTableWidget(0,3);self.telemetry.setHorizontalHeaderLabels(['Показатель / канал','Значение','Единица'])
        self._configure_table(self.telemetry);self.telemetry.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch);self.telemetry.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.ResizeToContents);self.telemetry.horizontalHeader().setSectionResizeMode(2,QHeaderView.ResizeMode.ResizeToContents);tabs.addTab(self.telemetry,'Телеметрия')
        self.sensor_page=self._build_sensor_page();tabs.addTab(self.sensor_page,'Датчики / TXT')
        self.warning_table=QTableWidget(0,3);self.warning_table.setHorizontalHeaderLabels(['Уровень','Платформа','Предупреждение']);self._configure_table(self.warning_table)
        for i in (0,1):self.warning_table.horizontalHeader().setSectionResizeMode(i,QHeaderView.ResizeMode.ResizeToContents)
        self.warning_table.horizontalHeader().setSectionResizeMode(2,QHeaderView.ResizeMode.Stretch);self.warning_table.cellDoubleClicked.connect(self._warning_selected);self.warning_tab_index=tabs.addTab(self.warning_table,'Предупреждения')
        self.log_page=QWidget();l=QVBoxLayout(self.log_page);l.setContentsMargins(12,12,12,8)
        filters=QHBoxLayout();filters.addWidget(text('Журнал сеанса','section'));filters.addStretch();self.log_scope=QComboBox();self.log_scope.addItems(['Все устройства','Выбранное устройство']);self.log_scope.currentIndexChanged.connect(lambda _:self._refresh());filters.addWidget(self.log_scope)
        self.log_level=QComboBox();self.log_level.addItems(['Все события','Предупреждения и ошибки']);self.log_level.currentIndexChanged.connect(lambda _:self._refresh());filters.addWidget(self.log_level);l.addLayout(filters)
        self.log=QTextEdit();self.log.setReadOnly(True);self.log.document().setMaximumBlockCount(400);l.addWidget(self.log);tabs.addTab(self.log_page,'События')
        self.profile_details=text('',wrap=True);self.profile_details.setMargin(20);self.profile_details.setAlignment(Qt.AlignmentFlag.AlignTop|Qt.AlignmentFlag.AlignLeft);tabs.addTab(self.profile_details,'Профиль')
        self.camera_page=self._empty_page('camera','Видеопоток не настроен','Для выбранной платформы нет источника видео.\nДобавьте провайдер потока после выбора оборудования.\nСимуляция не создаёт фиктивное изображение.');tabs.addTab(self.camera_page,'Камера')
        self.integration_page=self._empty_page('connect','Подключение оборудования','Сейчас используется локальный MockAdapter.\nРеальный транспорт подключается через RobotAdapter.\nПротокол и оборудование ещё не выбраны.');tabs.addTab(self.integration_page,'Интеграция')
        tabs.currentChanged.connect(self._panel_changed)
        return tabs

    @staticmethod
    def _configure_table(table):
        table.verticalHeader().hide();table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers);table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows);table.setAlternatingRowColors(True);table.setShowGrid(False);table.verticalHeader().setDefaultSectionSize(34)

    def _empty_page(self,symbol,title,description):
        w=QWidget();v=QVBoxLayout(w);v.setContentsMargins(28,24,28,24);v.addStretch();pic=text('');pic.setPixmap(icon(symbol,COLORS['accent'],48).pixmap(48,48));pic.setAlignment(Qt.AlignmentFlag.AlignCenter);v.addWidget(pic)
        h=text(title,'inspectorTitle');h.setAlignment(Qt.AlignmentFlag.AlignCenter);v.addWidget(h)
        d=text(description,'muted',True);d.setAlignment(Qt.AlignmentFlag.AlignCenter);v.addWidget(d);v.addStretch();return w

    def _open_platform_card(self, item):
        was_fleet = self._workspace_mode == 'fleet_map'
        self.platform_list.setCurrentItem(item)
        mode = 'sensors' if self.selected_id in self._replays else 'map'
        if self._workspace_mode != mode or self.pages.currentWidget() is not self.native_page:
            self._set_workspace(mode)
        if was_fleet and mode == 'map':
            self.map.fit_map()

    def _select_platform_by_kind(self, kind):
        for pid, state in self.service.platforms.items():
            if state.info.kind == kind:
                self._select_platform(pid)
                return

    def _sync_map_mode(self):
        is_fleet = self._workspace_mode == 'fleet_map'
        if hasattr(self, 'fleet_card'):
            self.fleet_card.active = is_fleet
            self.fleet_card.update()
        if hasattr(self, 'map'):
            key = ('fleet',) if is_fleet else (self.selected_id, self.selected_id in self._replays)
            if self._map_view_key != key:
                if self._map_view_key is not None:
                    self._map_views[self._map_view_key] = (self.map.zoom, QPointF(self.map.pan))
                self.map.zoom, self.map.pan = self._map_views.get(key, (1.0, QPointF()))
                self._map_view_key = key
            self.map.multi_platform = is_fleet
            self.map_title.setText('Общая карта (демо; TXT отдельно)' if is_fleet else 'Локальная карта')
            for cb in self.kind_filters.values():
                cb.setVisible(is_fleet)
            self.map.update()

    def _set_section(self, section):
        if section == 'simulation':
            fleet = self._fleet_page
            if fleet is not None and self.pages.currentWidget() is fleet and fleet.session.active:
                self.section_buttons[section].setChecked(True)
                return
            lesson = self._gazebo_page
            if lesson is not None and self.pages.currentWidget() is lesson and lesson.session_active:
                self.section_buttons[section].setChecked(True)
                return
            self._show_section(section, self.simulation_page)
        elif section == 'settings':
            self.settings_motion.setChecked(self._reduced_motion)
            self._show_section(section, self.settings_page)
        elif section == 'history':
            self._select_subpanel(self._history_panel)
        elif section == 'analytics':
            self._select_subpanel(self._analytics_panel)
        else:
            mode = 'map' if section in ('desktop', 'control') else section
            if section == 'control' and self.selected_id in self._replays:
                mode = 'sensors'
            self._set_workspace(mode, section=section)

    def _show_section(self, section, page):
        self._release_manual()
        if self._fleet_page is not None and self.pages.currentWidget() is self._fleet_page and page is not self._fleet_page:
            self._fleet_page.session.stop()
            self._fleet_live(False)
        if self._gazebo_page is not None and self.pages.currentWidget() is self._gazebo_page and page is not self._gazebo_page:
            self._gazebo_page.stop()
            self.statusBar().clearMessage()
        self._active_section = section
        # Reserve the wider navigation rail for scenes. Map and replay keep their native tools.
        self.navigation_panel.setMaximumWidth(16777215 if section == 'simulation' else 180)
        self.section_title.setText(SECTIONS[section][0])
        secondary = page is self.native_page and self._workspace_mode in ('camera', 'details')
        for key, control in self.section_buttons.items():
            control.setChecked(key == section and not secondary)
        self.view_buttons['camera'].setChecked(page is self.native_page and self._workspace_mode == 'camera')
        self.pages.setCurrentWidget(page)
        self.platform_sidebar.setVisible(section != 'control')
        self.overall_status.setVisible(page is self.native_page)
        self.workspace_stop.setText('Стоп' if page in (self._fleet_page, self._gazebo_page) else 'Стоп демо')
        self.workspace_stop.setVisible(page is not self.native_page)
        history = section == 'history'
        self.subnav.setVisible(history or section == 'analytics')
        for key, control in self.subnav_buttons.items():
            control.setVisible(key in ('events', 'recordings') if history else key not in ('events', 'recordings'))
            control.setChecked(key == (self._history_panel if history else self._analytics_panel))

    def _select_subpanel(self, key):
        if key in ('events', 'recordings'):
            self._history_panel = key
            section = 'history'
        else:
            self._analytics_panel = key
            section = 'analytics'
        if key == 'events':
            self._set_workspace('events')
        else:
            self._show_section(section, self.recordings_page)
            self.recordings_page.show_section(key)

    def _set_workspace(self, mode, *, section=None):
        if mode == 'fleet_map' and self.selected_id in self._replays:
            self.statusBar().showMessage('Выберите демо-платформу для общей карты; TXT имеет отдельные координаты.', 5000)
            self.section_buttons['fleet_map'].setChecked(False)
            return
        self._workspace_mode = mode
        if mode == 'events':
            self._history_panel = 'events'
        self._show_section(section or NATIVE_SECTION[mode], self.native_page)
        self._sync_map_mode()
        with QSignalBlocker(self.tabs):
            self.tabs.setVisible(mode not in ('map', 'fleet_map'))
            self.map_page.setVisible(mode in ('map', 'fleet_map', 'sensors'))
            height = max(self.splitter.height(), 1)
            if mode in ('map', 'fleet_map'):
                self.splitter.setSizes([height, 0])
            elif mode == 'sensors':
                self.tabs.setCurrentWidget(self.sensor_page)
                self.splitter.setSizes([max(240, int(height * .64)), max(215, int(height * .36))])
            else:
                self.tabs.setCurrentWidget({'telemetry': self.telemetry, 'events': self.log_page,
                                            'camera': self.camera_page}[mode])
                self.splitter.setSizes([0, height])
        self._animate_context()
        self._refresh()

    def _show_details(self, page):
        self._workspace_mode = 'details'
        self._show_section('desktop', self.native_page)
        with QSignalBlocker(self.tabs):
            self.tabs.show()
            self.map_page.hide()
            self.tabs.setCurrentWidget(page)
        self._sync_map_mode()
        self.splitter.setSizes([0, max(self.splitter.height(), 1)])
        self._animate_context()

    def _panel_changed(self, index):
        # Existing callers may select diagnostic widgets directly.
        page = self.tabs.widget(index)
        if page is None:
            return
        modes = {self.sensor_page: 'sensors', self.telemetry: 'telemetry',
                 self.log_page: 'events', self.camera_page: 'camera'}
        if page in modes:
            self._set_workspace(modes[page])
        else:
            self._show_details(page)

    def _filter_platforms(self,query):
        query=query.strip().casefold();visible=0
        for row in range(self.platform_list.count()):
            item=self.platform_list.item(row);s=self.service.platforms[item.data(Qt.ItemDataRole.UserRole)]
            match=query in f'{s.info.name} {s.info.kind} {s.info.id}'.casefold();item.setHidden(not match);visible+=match
        if hasattr(self,'search_empty'):self.search_empty.setVisible(visible==0)

    def _control_context_changed(self,index):
        self._release_manual()
        if index==1 and hasattr(self,'tabs') and self._workspace_mode not in ('map','fleet_map'):
            self._set_workspace('map')

    def _animate_context(self):
        if not hasattr(self,'_fade'):return
        self._fade.stop();self._fade_effect.setOpacity(1.0)
        if not self._reduced_motion:
            self._fade.setStartValue(.82);self._fade.setEndValue(1.0);self._fade.start()

    def _toggle_fullscreen(self):
        self._release_manual()
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def _layout_settings(self, widget, accept_button):
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        layout.addWidget(text('Интерфейс', 'inspectorTitle'))
        reduced = QCheckBox('Уменьшить анимацию')
        reduced.setChecked(self._reduced_motion)
        layout.addWidget(reduced)
        layout.addWidget(text('Тема Khokhloma · системная типографика', 'muted', True))
        layout.addWidget(divider())
        layout.addWidget(text('Локальная учебная среда', 'section'))
        layout.addWidget(text('Координаты заданы в метрах внутри условного поля.', 'muted', True))
        buttons = QDialogButtonBox(accept_button | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(accept_button).setText('Сохранить')
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('Отмена')
        layout.addWidget(buttons)
        layout.addStretch()
        return reduced, buttons

    def _build_settings_page(self):
        page = QFrame(objectName='surface')
        self.settings_motion, buttons = self._layout_settings(page, QDialogButtonBox.StandardButton.Save)
        buttons.accepted.connect(self._apply_workspace_settings)
        buttons.rejected.connect(lambda: self.settings_motion.setChecked(self._reduced_motion))
        return page

    def _apply_workspace_settings(self):
        self.set_reduced_motion(self.settings_motion.isChecked())
        if self._workspace_settings is not None:
            self._workspace_settings.setValue('workspace/reduced_motion', self._reduced_motion)
        self.statusBar().showMessage('Настройки интерфейса сохранены.', 3500)

    def _open_settings(self):
        self._release_manual()
        dialog = QDialog(self)
        dialog.setWindowTitle('Настройки рабочего пространства')
        dialog.setMinimumWidth(420)
        reduced, buttons = self._layout_settings(dialog, QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.set_reduced_motion(reduced.isChecked())

    def _restore_workspace(self):
        settings = self._workspace_settings
        if settings is None:
            return
        geometry = settings.value('workspace/geometry')
        if isinstance(geometry, QByteArray):
            self.restoreGeometry(geometry)
        self.set_reduced_motion(settings.value('workspace/reduced_motion', False, type=bool))
        section = settings.value('workspace/section', 'desktop', type=str)
        self._set_section(section if section in SECTIONS else 'desktop')

    def _save_workspace(self):
        settings = self._workspace_settings
        if settings is not None:
            settings.setValue('workspace/geometry', self.saveGeometry())
            settings.setValue('workspace/section', self._active_section)
            settings.setValue('workspace/platform', self.selected_id)
            settings.setValue('workspace/reduced_motion', self._reduced_motion)

    def set_reduced_motion(self,enabled):
        self._reduced_motion=bool(enabled)
        if enabled:self._fade.stop();self._fade_effect.setOpacity(1.0)

    def _record_command(self,method,error=None):
        names={'connect':'Подключение','disconnect':'Отключение','stop':'STOP','set_route':'Маршрут','start_mission':'START','pause_mission':'PAUSE','resume_mission':'RESUME','cancel_mission':'Отмена миссии','reset':'Сброс','takeoff':'Взлёт','land':'Посадка','set_altitude':'Высота'}
        self._command_results[self.selected_id]=(f'Отклонено · {error}' if error else f'Принято локальной моделью · {names.get(method,method)}',bool(error))

    def _refresh_workspace(self):
        state=self._display_state();player=self._replays.get(self.selected_id)
        self.context_title.setText(state.info.name.replace(' — заглушка','') if state.info.name.endswith(' — заглушка') else state.info.name)
        self.context_mode.setText('TXT / RECORDING' if player else mode_text(state))
        self.fleet_count.setText(str(len(self.service.platforms)))
        for row in range(self.platform_list.count()):
            item=self.platform_list.item(row);s=self.service.platforms[item.data(Qt.ItemDataRole.UserRole)];rp=self._replays.get(s.info.id)
            age=s.telemetry_age_s;stale=s.connected and (age is None or age>2)
            critical=any(w.level=='CRITICAL' for w in warnings_for(s))
            status='TXT · запись' if rp else 'Отключено' if not s.connected else 'Устаревшие данные' if stale else mode_text(s)
            color=COLORS['accent'] if rp else COLORS['neutral'] if not s.connected else COLORS['danger'] if critical else COLORS['warning'] if stale else COLORS['success']
            data={'kind':s.info.kind,'id':s.info.id,'name':s.info.name.replace(' — заглушка',''),'status':status,'color':color,'metrics':('Данные из файла' if rp else f'Заряд {self._percent_text(s,"battery_percent")}   ·   Связь {self._percent_text(s,"link_quality_percent")}')}
            if item.data(Qt.ItemDataRole.UserRole+1)!=data:item.setData(Qt.ItemDataRole.UserRole+1,data)
        self.platform_list.viewport().update()
        if hasattr(self,'fleet_card'):
            connected=sum(st.connected for st in self.service.platforms.values())
            self.fleet_card.platform_count=len(self.service.platforms)
            self.fleet_card.connected_count=connected
            self.fleet_card.status_text=f'{connected} из {len(self.service.platforms)} подключено'
            self.fleet_card.selected_kind=state.info.kind
            self.fleet_card.update()
        result,error=(('TXT · управление отключено',False) if player else self._command_results.get(self.selected_id,('Ожидание команды',False)));self.command_status.setText(result);self.command_status.setToolTip(result)
        self.command_status.setStyleSheet(
            f"color: {COLORS['danger']}; background: {COLORS['danger_soft']}; padding: 9px; border-radius: 6px;" if error else ''
        )
        self.route_points.setVisible(player is None)
        self.mission_progress.setVisible(player is None)
        if player:self.route_info.setText('TXT · траектория из файла')
        self.route_hint.setText('Просмотр записи. Маршрут симулятора скрыт; для управления нажмите «К симуляции».' if player else 'Запуск маршрута доступен в фазе «Полёт».' if not state.steerable else 'Включите «Добавлять точки» и укажите их на карте. Одна точка — переход к цели.')
        self.mission_progress.setRange(0,max(len(state.route),1));self.mission_progress.setValue(min(state.waypoint_index,len(state.route)))
        signature=(self.selected_id,tuple((p.x,p.y) for p in state.route),state.waypoint_index,state.mission_status)
        if getattr(self,'_route_signature',None)!=signature:
            self._route_signature=signature;self.route_points.clear()
            for i,p in enumerate(state.route):
                status='Пройдена' if i<state.waypoint_index else 'Цель' if i==state.waypoint_index and state.mission_status in ('RUNNING','PAUSED') else 'Точка'
                self.route_points.addItem(f'{i+1:02}  {status}    {p.x:g} / {p.y:g} м')
        self.speed_trace.set_samples(deque() if player else self._speed_history[self.selected_id])
        self.connection_button.setText('')
        self.connection_button.setToolTip('Источник TXT' if player else 'Отключить демо' if state.connected else 'Подключить демо')
        self.connection_button.setAccessibleName(self.connection_button.toolTip())

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'speed_trace'):
            self.speed_trace.setVisible(self.height()>=980)

    def _sample_metrics(self):
        now=time.monotonic()
        if now-self._last_sample<.2:return
        self._last_sample=now
        for pid,s in self.service.platforms.items():
            # Recordings have their own timeline; never mix their values with live history.
            if pid in self._replays:continue
            fresh=s.connected and s.telemetry_age_s is not None and s.telemetry_age_s<=2
            self._speed_history[pid].append(s.speed if fresh else None)
