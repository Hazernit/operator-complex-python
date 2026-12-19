"""Visual tokens and small native Qt components; no transport dependencies."""
from __future__ import annotations

from collections import deque
from string import Template
from PySide6.QtCore import QPointF, QRectF, Qt, QSize
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QStyledItemDelegate, QStyle, QWidget

COLORS = {
    # Khokhloma workspace reference. Keep action, alert and sensor colours distinct.
    'header': '#25272b',
    'canvas': '#141619', 'surface': '#202226', 'sidebar': '#202226',
    'text': '#eeeeee', 'muted': '#999999', 'neutral': '#abb1b5',
    'line': '#41474b', 'control': '#80878d',
    'accent': '#d5b36c', 'accent_strong': '#e6c37a', 'accent_soft': '#51452e',
    'hover': '#353b40', 'alternate': '#262b2e',
    'action': '#a92721', 'action_hover': '#b6352b', 'action_pressed': '#862018',
    'on_action': '#fff3dc', 'disabled': '#40342b', 'on_disabled': '#d4b98a',
    'success': '#6ee7a4', 'success_soft': '#263021',
    'warning': '#e6c37a', 'warning_soft': '#362816',
    'danger': '#ffd4d2', 'danger_soft': '#321d20', 'danger_border': '#d68b89',
    'danger_hover': '#462427', 'danger_pressed': '#542b2d',
    'info': '#a9c7eb', 'info_soft': '#252936',
    # Keep map layers and platform types visually distinguishable.
    'map': '#17130f', 'map_minor': '#302619', 'map_major': '#51402d',
    'map_obstacle': '#433426', 'track': '#b6a3e4', 'lidar': '#7cc0b3',
    'sonar': '#e79d86', 'drone': '#8db1ed', 'boat': '#6ee7a4',
}
SPACE = (4, 8, 12, 16, 24, 32)
MOTION = {'micro': 120, 'context': 180, 'layout': 220}

STYLE = Template('''
QWidget { font-family: ".AppleSystemUIFont", "Segoe UI", "DejaVu Sans"; font-size: 13px; color: $text; }
QMainWindow, QWidget#workspace { background: $canvas; }
QWidget#sidebar { background: $sidebar; border-right: 1px solid $line; }
QFrame#workspaceHeader { background: $header; border-bottom: 1px solid $line; }
QLabel#workspaceName { font-size: 24px; font-weight: 700; color: $accent; }
QLabel#sceneTitle { font-size: 18px; font-weight: 600; color: $accent; }
QLabel#sceneValue { font-size: 17px; color: $text; }
QFrame#sceneCanvas { background: $alternate; border: 1px solid $line; border-radius: 12px; }
QFrame#navigation { background: $sidebar; border-right: 1px solid $line; }
QWidget#inspector, QWidget#commandPage, QFrame#surface { background: $surface; }
QFrame#surface { border: 1px solid $line; border-radius: 10px; }
QFrame#metric { background: transparent; border: none; }
QFrame#divider { background: $line; max-height: 1px; }
QLabel { background: transparent; }
QLabel#brand { font-size: 17px; font-weight: 650; color: $accent_strong; }
QLabel#heading { font-size: 26px; font-weight: 650; color: $accent_strong; }
QLabel#section { font-size: 11px; font-weight: 600; color: $muted; }
QLabel#muted, QLabel#sidebarNote { color: $muted; font-size: 12px; }
QLabel#metricValue { font-size: 23px; font-weight: 550; }
QLabel#metricCaption { font-size: 11px; font-weight: 600; color: $muted; }
QPushButton#mapTool { padding: 2px; }
QLabel#positionValue { font-size: 18px; font-weight: 550; letter-spacing: -0.4px; }
QLabel#badge { color: $accent_strong; background: $accent_soft; border-radius: 5px; padding: 4px 8px; font-size: 11px; font-weight: 600; }
QLabel#warning { color: $warning; font-size: 11px; }
QLabel#inspectorTitle { font-size: 17px; font-weight: 600; color: $accent_strong; }
QLabel#commandStatus { color: $accent_strong; background: $accent_soft; padding: 9px; border-radius: 6px; font-size: 11px; }
QPushButton, QToolButton { background: $surface; border: 1px solid $control; border-radius: 6px; padding: 7px 11px; font-weight: 500; }
QPushButton:hover, QToolButton:hover { background: $hover; border-color: $accent; }
QPushButton:pressed, QToolButton:pressed { background: $accent_soft; }
QPushButton:focus, QToolButton:focus, QLineEdit:focus, QComboBox:focus { border: 1px solid $accent_strong; }
QPushButton:disabled, QToolButton:disabled { color: $on_disabled; background: $disabled; border-color: $line; }
QPushButton#primary { background: $action; color: $on_action; border-color: $accent; }
QPushButton#primary:hover { background: $action_hover; }
QPushButton#primary:pressed { background: $action_pressed; }
QPushButton#primary:disabled { background: $disabled; border-color: $control; color: $on_disabled; }
QPushButton#stop { background: $danger_soft; border-color: $danger_border; color: $danger; padding: 10px; font-weight: 650; }
QPushButton#stop:hover { background: $danger_hover; }
QPushButton#stop:pressed { background: $danger_pressed; }
QPushButton#primary:focus, QPushButton#stop:focus { border-color: $on_action; }
QPushButton#direction { background: $alternate; padding: 3px; border-radius: 8px; font-size: 21px; }
QPushButton#direction:pressed { color: $accent_strong; background: $hover; }
QPushButton#quiet { background: transparent; border-color: transparent; color: $muted; text-align: left; padding: 8px; }
QPushButton#quiet:hover, QPushButton#quiet:focus { background: $accent_soft; color: $text; }
QPushButton#quiet:focus, QPushButton#nav:focus { border-color: $accent_strong; }
QPushButton#nav { background: transparent; border-color: transparent; color: $muted; padding: 6px 10px; }
QPushButton#nav:checked { background: $accent_soft; color: $accent_strong; border-color: $control; }
QPushButton#nav:checked:focus { border-color: $accent_strong; }
QPushButton#nav:hover { background: $hover; }
QPushButton#workspaceNav { background: transparent; border-color: transparent; color: $text; padding: 9px; font-size: 15px; text-align: left; }
QPushButton#workspaceNav:hover { background: $hover; }
QPushButton#workspaceNav:checked { background: $accent_soft; color: $accent_strong; border-color: $control; }
QPushButton#workspaceNav:focus { border-color: $accent_strong; }
QLineEdit, QComboBox {
    background: $surface; border: 1px solid $control; border-radius: 6px; padding: 7px 9px;
    selection-background-color: $accent; selection-color: $canvas;
}
QComboBox::drop-down { border: none; width: 19px; }
QComboBox QAbstractItemView { background: $surface; selection-background-color: $accent_soft; selection-color: $text; }
QListWidget { background: transparent; border: none; outline: none; }
QListWidget::item { border: none; }
QListView#lessonJournal { background: $surface; border: 1px solid $line; border-radius: 6px; }
QListView#lessonJournal::item { padding: 3px 6px; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QTabWidget::pane { background: $surface; border: none; }
QTabBar::tab { background: $alternate; color: $muted; padding: 7px 14px; border-bottom: 1px solid $line; }
QTabBar::tab:selected { background: $accent_soft; color: $accent_strong; border-bottom: 2px solid $accent; }
QTableWidget {
    background: $surface; alternate-background-color: $alternate; border: none; gridline-color: $map_major;
    selection-background-color: $hover; selection-color: $text;
}
QHeaderView::section { background: $accent_soft; border: none; border-bottom: 1px solid $line; color: $muted; padding: 9px; font-size: 11px; font-weight: 500; }
QTableCornerButton::section { background: $accent_soft; border: none; }
QTextEdit { background: $surface; border: none; font-family: "Menlo", "Consolas", monospace; font-size: 11px; padding: 6px; }
QProgressBar { border: none; background: $hover; border-radius: 2px; max-height: 4px; }
QProgressBar::chunk { background: $accent; border-radius: 2px; }
QSlider::groove:horizontal { height: 4px; background: $hover; border-radius: 2px; }
QSlider::sub-page:horizontal { background: $accent; border-radius: 2px; }
QSlider::handle:horizontal { width: 13px; margin: -5px 0; background: $surface; border: 2px solid $accent; border-radius: 7px; }
QCheckBox { spacing: 7px; font-size: 12px; }
QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid $control; border-radius: 4px; background: $surface; }
QCheckBox::indicator:checked { background: $accent; border-color: $accent; }
QCheckBox::indicator:disabled { background: $disabled; border-color: $line; }
QSplitter::handle { background: $map_minor; }
QSplitter::handle:hover { background: $control; }
QScrollBar:vertical { background: transparent; width: 7px; margin: 2px; }
QScrollBar::handle:vertical { background: $control; border-radius: 2px; min-height: 25px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QStatusBar { background: $canvas; color: $muted; font-size: 11px; border-top: 1px solid $line; }
QStatusBar::item { border: none; }
QMenu { background: $surface; border: 1px solid $control; padding: 5px; }
QMenu::item { padding: 7px 20px 7px 10px; border-radius: 4px; }
QMenu::item:selected { background: $hover; color: $accent_strong; }
QToolTip { color: $text; background: $surface; border: 1px solid $control; padding: 6px; }
QDialog { background: $canvas; }
''').substitute(COLORS)


def draw_symbol(p: QPainter, name: str, color=COLORS['muted']):
    """Original stroke icons in a consistent 24 × 24 coordinate space."""
    p.setPen(QPen(QColor(color), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if name in ('БПЛА', 'drone'):
        p.drawLine(7, 7, 17, 17); p.drawLine(7, 17, 17, 7)
        for x, y in ((6, 6), (18, 6), (6, 18), (18, 18)):
            p.drawEllipse(QPointF(x, y), 3.3, 3.3)
        p.drawRoundedRect(QRectF(9, 9, 6, 6), 2, 2)
    elif name in ('НРТК', 'ground'):
        p.drawRoundedRect(QRectF(5, 7, 14, 10), 2, 2)
        for x, y in ((6, 4), (15, 4), (6, 18), (15, 18)):
            p.drawRoundedRect(QRectF(x, y, 3, 3), 1, 1)
        p.drawLine(12, 8, 12, 4)
    elif name in ('БЭК', 'boat'):
        p.drawPolygon(QPolygonF([QPointF(3, 14), QPointF(7, 20), QPointF(17, 20), QPointF(21, 14), QPointF(12, 10)]))
        p.drawLine(8, 11, 8, 6); p.drawLine(8, 6, 16, 6); p.drawLine(16, 6, 16, 11)
        p.drawLine(12, 6, 12, 3)
    elif name == 'map':
        p.drawPolyline(QPolygonF([QPointF(3, 5), QPointF(9, 3), QPointF(15, 6), QPointF(21, 3), QPointF(21, 19), QPointF(15, 22), QPointF(9, 19), QPointF(3, 21), QPointF(3, 5)]))
        p.drawLine(9, 3, 9, 19); p.drawLine(15, 6, 15, 22)
    elif name == 'chart':
        p.drawLine(4, 3, 4, 20); p.drawLine(4, 20, 21, 20)
        p.drawPolyline(QPolygonF([QPointF(7, 15), QPointF(11, 10), QPointF(15, 13), QPointF(20, 6)]))
    elif name == 'sensor':
        for r in (4, 8): p.drawArc(QRectF(12-r, 12-r, 2*r, 2*r), 20*16, 140*16)
        p.drawLine(12, 12, 17, 6); p.drawEllipse(QPointF(12, 12), 1.5, 1.5)
        p.drawLine(5, 20, 12, 12); p.drawLine(19, 20, 12, 12)
    elif name == 'log':
        p.drawRoundedRect(QRectF(4, 3, 16, 18), 2, 2)
        for y in (8, 12, 16): p.drawLine(8, y, 16, y)
    elif name == 'camera':
        p.drawRoundedRect(QRectF(3, 6, 13, 12), 2, 2)
        p.drawPolygon(QPolygonF([QPointF(16, 10), QPointF(21, 7), QPointF(21, 17), QPointF(16, 14)]))
    elif name == 'settings':
        for y, x in ((6, 9), (12, 16), (18, 7)):
            p.drawLine(3, y, x-2, y); p.drawLine(x+2, y, 21, y); p.drawEllipse(QPointF(x, y), 2, 2)
    elif name == 'export':
        p.drawLine(12, 15, 12, 3); p.drawLine(8, 7, 12, 3); p.drawLine(12, 3, 16, 7)
        p.drawPolyline(QPolygonF([QPointF(4, 13), QPointF(4, 21), QPointF(20, 21), QPointF(20, 13)]))
    elif name == 'reset':
        p.drawArc(QRectF(4, 4, 16, 16), -45*16, 290*16)
        p.drawPolyline(QPolygonF([QPointF(3, 3), QPointF(3, 10), QPointF(10, 10)]))
    elif name == 'center':
        p.drawEllipse(QPointF(12, 12), 6, 6); p.drawEllipse(QPointF(12, 12), 1.8, 1.8)
        for a,b,c,d in ((12,2,12,5),(12,19,12,22),(2,12,5,12),(19,12,22,12)): p.drawLine(a,b,c,d)
    elif name == 'fullscreen':
        for points in (((3,9),(3,3),(9,3)),((15,3),(21,3),(21,9)),((21,15),(21,21),(15,21)),((9,21),(3,21),(3,15))):
            p.drawPolyline(QPolygonF([QPointF(*pt) for pt in points]))
    elif name == 'search':
        p.drawEllipse(QPointF(10, 10), 6, 6); p.drawLine(15,15,21,21)
    elif name == 'connect':
        p.drawArc(QRectF(4, 4, 16, 16), 130*16, 280*16); p.drawLine(12, 2, 12, 12)
    elif name == 'route':
        p.drawEllipse(QPointF(5,18),2,2); p.drawEllipse(QPointF(19,5),2,2)
        path=QPainterPath(QPointF(7,18));path.cubicTo(24,18,0,5,17,5);p.drawPath(path)
    elif name == 'stop':
        p.drawRoundedRect(QRectF(6,6,12,12),1,1)
    else:
        p.drawEllipse(QPointF(12,12),8,8); p.drawLine(12,7,12,13); p.drawPoint(12,17)


def icon(name, color=COLORS['muted'], size=18):
    pix=QPixmap(size*2, size*2); pix.fill(Qt.GlobalColor.transparent); pix.setDevicePixelRatio(2)
    p=QPainter(pix); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.scale(size/24,size/24)
    draw_symbol(p,name,color); p.end(); return QIcon(pix)


class PlatformDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        painter.save(); painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect=QRectF(option.rect).adjusted(1,3,-1,-3)
        selected=bool(option.state & QStyle.StateFlag.State_Selected)
        painter.setPen(QPen(QColor(COLORS['line'] if not selected else COLORS['control']),1))
        painter.setBrush(QColor(COLORS['accent_soft'] if selected else COLORS['surface']))
        painter.drawRoundedRect(rect,8,8)
        if selected:
            painter.setPen(Qt.PenStyle.NoPen); painter.setBrush(QColor(COLORS['accent']))
            painter.drawRoundedRect(QRectF(rect.x()+1,rect.y()+16,3,rect.height()-32),1.5,1.5)
        data=index.data(Qt.ItemDataRole.UserRole+1) or {}
        x,y=rect.x()+13,rect.y()+13
        painter.setPen(Qt.PenStyle.NoPen); painter.setBrush(QColor(COLORS['hover'] if selected else COLORS['alternate']))
        painter.drawRoundedRect(QRectF(x,y,32,32),7,7)
        painter.save(); painter.translate(x+6,y+6); painter.scale(20/24,20/24)
        draw_symbol(painter,data.get('kind',''), COLORS['accent'] if selected else COLORS['muted']); painter.restore()
        font=QFont(option.font); font.setPointSize(12); font.setWeight(QFont.Weight.DemiBold); painter.setFont(font); painter.setPen(QColor(COLORS['text']))
        name=data.get('name','Платформа')
        painter.drawText(QRectF(x+42,y-1,rect.width()-70,20),Qt.AlignmentFlag.AlignLeft,painter.fontMetrics().elidedText(name,Qt.TextElideMode.ElideRight,int(rect.width()-70)))
        font.setPointSize(9);font.setWeight(QFont.Weight.Normal);painter.setFont(font);painter.setPen(QColor(COLORS['muted']))
        painter.drawText(QRectF(x+42,y+18,rect.width()-70,18),Qt.AlignmentFlag.AlignLeft,data.get('id',''))
        status=data.get('status','Отключено');color=data.get('color',COLORS['neutral'])
        painter.setPen(Qt.PenStyle.NoPen);painter.setBrush(QColor(color));painter.drawEllipse(QPointF(x+3,y+53),3,3)
        painter.setPen(QColor(color));painter.drawText(QRectF(x+13,y+44,rect.width()-32,18),Qt.AlignmentFlag.AlignLeft,status)
        painter.setPen(QColor(COLORS['muted']))
        painter.drawText(QRectF(x,y+67,rect.width()-25,18),Qt.AlignmentFlag.AlignLeft,data.get('metrics',''))
        painter.restore()

    def sizeHint(self, option, index): return QSize(205,112)


class Sparkline(QWidget):
    """A bounded trace of actual samples; unavailable intervals break the line."""
    def __init__(self, parent=None):
        super().__init__(parent); self.samples=deque(maxlen=150);self.setMinimumHeight(52)
        self.setAccessibleName('График измеренной скорости за последние 30 секунд')
    def set_samples(self, samples): self.samples=samples;self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(self.rect()).adjusted(1,6,-1,-8)
        p.setPen(QPen(QColor(COLORS['line']),1));p.drawLine(r.bottomLeft(),r.bottomRight())
        valid=[v for v in self.samples if v is not None]
        if len(valid)<2:
            p.setPen(QColor(COLORS['muted']));p.drawText(r,Qt.AlignmentFlag.AlignCenter,'Ожидание измерений');return
        peak=max(max(valid),0.2);path=QPainterPath();active=False
        for i,v in enumerate(self.samples):
            if v is None:active=False;continue
            point=QPointF(r.left()+r.width()*i/max(len(self.samples)-1,1),r.bottom()-r.height()*v/peak)
            if active:path.lineTo(point)
            else:path.moveTo(point);active=True
        p.setPen(QPen(QColor(COLORS['accent']),1.8));p.drawPath(path)


class FleetCardWidget(QWidget):
    """4th sidebar card for the multi-platform map with clickable robot icons."""

    def __init__(self, on_open, on_select_kind, parent=None):
        super().__init__(parent)
        self._on_open = on_open
        self._on_select_kind = on_select_kind
        self.active = False
        self.selected_kind = 'НРТК'
        self.status_text = 'Нет данных'
        self.platform_count = 0
        self.connected_count = 0
        self.setAccessibleName('Общая карта учебных платформ')
        self.setFixedHeight(112)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip('Открыть общую карту всех трёх платформ. Клик по иконке робота переключает активную карточку.')

    def _icon_rects(self, rect):
        x = rect.x() + 13
        y = rect.y() + 65
        w = (rect.width() - 36) / 3
        return [
            ('БПЛА', QRectF(x, y, w, 26)),
            ('НРТК', QRectF(x + w + 5, y, w, 26)),
            ('БЭК', QRectF(x + 2 * (w + 5), y, w, 26)),
        ]

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 3, -1, -3)
        painter.setPen(QPen(QColor(COLORS['control'] if self.active else COLORS['line']), 1))
        painter.setBrush(QColor(COLORS['accent_soft'] if self.active else COLORS['surface']))
        painter.drawRoundedRect(rect, 8, 8)
        if self.active:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(COLORS['accent']))
            painter.drawRoundedRect(QRectF(rect.x() + 1, rect.y() + 16, 3, rect.height() - 32), 1.5, 1.5)

        x, y = rect.x() + 13, rect.y() + 13
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(COLORS['hover'] if self.active else COLORS['alternate']))
        painter.drawRoundedRect(QRectF(x, y, 32, 32), 7, 7)
        painter.save()
        painter.translate(x + 6, y + 6)
        painter.scale(20 / 24, 20 / 24)
        draw_symbol(painter, 'map', COLORS['accent'] if self.active else COLORS['muted'])
        painter.restore()

        font = QFont(self.font())
        font.setPointSize(12)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.setPen(QColor(COLORS['text']))
        painter.drawText(QRectF(x + 42, y - 1, rect.width() - 60, 20), Qt.AlignmentFlag.AlignLeft, 'Общая карта')

        font.setPointSize(9)
        font.setWeight(QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QColor(COLORS['muted']))
        painter.drawText(QRectF(x + 42, y + 18, rect.width() - 60, 18), Qt.AlignmentFlag.AlignLeft, f'all-platforms · {self.platform_count}')

        painter.setPen(Qt.PenStyle.NoPen)
        status_color = COLORS['success'] if self.connected_count and self.connected_count == self.platform_count else COLORS['warning'] if self.connected_count else COLORS['muted']
        painter.setBrush(QColor(status_color))
        painter.drawEllipse(QPointF(x + 3, y + 44), 3, 3)
        painter.setPen(QColor(status_color))
        painter.drawText(QRectF(x + 13, y + 35, rect.width() - 32, 18), Qt.AlignmentFlag.AlignLeft, self.status_text)

        font.setPointSize(8)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        for kind, box in self._icon_rects(rect):
            is_kind_selected = self.active and self.selected_kind == kind
            painter.setPen(QPen(QColor(COLORS['accent'] if is_kind_selected else COLORS['control']), 1))
            painter.setBrush(QColor(COLORS['hover'] if is_kind_selected else COLORS['surface']))
            painter.drawRoundedRect(box, 6, 6)
            painter.save()
            painter.translate(box.x() + 5, box.y() + 5)
            painter.scale(16 / 24, 16 / 24)
            draw_symbol(painter, kind, COLORS['accent'] if is_kind_selected else COLORS['muted'])
            painter.restore()
            painter.setPen(QColor(COLORS['accent_strong'] if is_kind_selected else COLORS['muted']))
            painter.drawText(QRectF(box.x() + 22, box.y(), box.width() - 24, box.height()),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, kind)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            rect = QRectF(self.rect()).adjusted(1, 3, -1, -3)
            for kind, box in self._icon_rects(rect):
                if box.contains(event.position()):
                    self._on_open()
                    self._on_select_kind(kind)
                    return
            self._on_open()
