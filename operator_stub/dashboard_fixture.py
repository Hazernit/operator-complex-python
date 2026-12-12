"""Просмотр учебной телеметрии в Qt на воспроизводимых локальных данных."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
import traceback

from PySide6.QtCore import QTimer, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QHeaderView, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from .dashboard_data import (
    DashboardData, DashboardReading, DashboardStatus, DashboardView, FixtureDashboardSource,
)
from .design import STYLE
from .models import PlatformInfo, Point, TEST_DATA_SOURCE


STATUS_TEXT = {
    DashboardStatus.LOADING: "Загрузка данных",
    DashboardStatus.EMPTY: "Нет данных",
    DashboardStatus.READY: "Данные актуальны",
    DashboardStatus.STALE: "Данные устарели",
    DashboardStatus.ERROR: "Ошибка источника",
}


def fixture_views(start: datetime) -> Iterator[DashboardView]:
    platforms = (
        PlatformInfo("fixture-uav", "БПЛА", "БПЛА", capabilities=()),
        PlatformInfo("fixture-ugv", "НРТК", "НРТК", capabilities=()),
        PlatformInfo("fixture-usv", "БЭК", "БЭК", capabilities=()),
    )
    uav, ugv, usv = platforms
    initial_at = start + timedelta(seconds=1)
    update_at = start + timedelta(seconds=2)
    uav_reading = DashboardReading(
        uav.id, initial_at, Point(18, 50), heading_deg=90, speed_mps=1.2,
        battery_percent=85, link_quality_percent=90,
    )
    ugv_reading = DashboardReading(
        ugv.id, initial_at, Point(18, 30), heading_deg=45, speed_mps=0,
        battery_percent=76, link_quality_percent=88,
    )
    source = FixtureDashboardSource(
        platforms,
        (uav_reading, ugv_reading),
        (
            replace(uav_reading, observed_at=update_at, position=Point(20, 50), speed_mps=2),
            replace(ugv_reading, observed_at=update_at, position=Point(19, 31), speed_mps=1),
            DashboardReading(
                usv.id, update_at, Point(18, 11), heading_deg=15, speed_mps=0.8,
                battery_percent=92, link_quality_percent=86,
            ),
        ),
    )
    data = DashboardData()
    yield data.view(start)
    data.accept_snapshot(source.initial_snapshot())
    yield data.view(initial_at)
    for reading in source.updates():
        data.apply_reading(reading)
    yield data.view(update_at)

    stale_at = update_at + timedelta(seconds=3)
    yield data.view(stale_at)
    data.set_error("Связь с тестовым источником потеряна")
    yield data.view(stale_at + timedelta(seconds=1))
    data.start_loading()
    yield data.view(stale_at + timedelta(seconds=2))
    restored_at = stale_at + timedelta(seconds=3)
    recovered = FixtureDashboardSource(
        platforms,
        tuple(replace(reading, observed_at=restored_at) for reading in source.updates()),
    )
    data.accept_snapshot(recovered.initial_snapshot())
    yield data.view(restored_at)


def _number(value: float | None) -> str:
    return "—" if value is None else f"{value:g}"


class DashboardFixtureWindow(QWidget):
    view_changed = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Оператор · Учебная телеметрия")
        self.setStyleSheet(STYLE)
        self.resize(880, 320)
        self.setMinimumSize(720, 270)
        self._frames: Iterator[DashboardView] = iter(())
        self._timer = QTimer(self)
        self._timer.setInterval(1300)
        self._timer.timeout.connect(self.advance)

        layout = QVBoxLayout(self)
        self.source = QLabel()
        self.source.setObjectName("muted")
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.source)
        layout.addWidget(self.status)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ("Платформа", "Состояние", "X / Y, м", "Курс, °", "Скорость, м/с", "Заряд, %", "Связь, %"),
        )
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        restart = QPushButton("Повторить сценарий")
        restart.clicked.connect(self.restart)
        layout.addWidget(restart, alignment=Qt.AlignmentFlag.AlignLeft)
        self.view_changed.connect(self._render)

    @Slot()
    def restart(self) -> None:
        self._frames = fixture_views(datetime.now(timezone.utc))
        self.advance()
        self._timer.start()

    @Slot(result=bool)
    def advance(self) -> bool:
        view = next(self._frames, None)
        if view is None:
            self._timer.stop()
            return False
        self.view_changed.emit(view)
        return True

    @Slot(object)
    def _render(self, view: DashboardView) -> None:
        self.source.setText(view.source_label or f"{TEST_DATA_SOURCE} · локальные фикстуры")
        self.status.setText(view.error or STATUS_TEXT[view.status])
        self.table.setRowCount(len(view.platforms))
        for row, platform in enumerate(view.platforms):
            reading = platform.reading
            position = reading.position if reading else None
            values = (
                platform.platform.name,
                STATUS_TEXT[platform.status],
                f"{position.x:g} / {position.y:g}" if position else "—",
                _number(reading.heading_deg if reading else None),
                _number(reading.speed_mps if reading else None),
                _number(reading.battery_percent if reading else None),
                _number(reading.link_quality_percent if reading else None),
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column >= 2:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, column, item)

    def closeEvent(self, event) -> None:
        self._timer.stop()
        super().closeEvent(event)


def run_fixture_dashboard(app: QApplication, *, smoke_test: bool, screenshot: Path | None) -> int:
    window = DashboardFixtureWindow()
    window.show()
    if not smoke_test and screenshot is None:
        window.restart()
        return app.exec()

    result = 1

    def inspect() -> None:
        nonlocal result
        observed = []

        def capture(view: DashboardView) -> None:
            rows = [
                tuple(window.table.item(row, column).text() for column in (1, 2))
                for row in range(window.table.rowCount())
            ]
            observed.append((view.status, rows))

        window.view_changed.connect(capture)
        try:
            window.restart()
            window._timer.stop()
            while window.advance():
                if screenshot is not None and observed[-1][0] is DashboardStatus.STALE:
                    screenshot.parent.mkdir(parents=True, exist_ok=True)
                    app.processEvents()
                    if not window.grab().save(str(screenshot)):
                        raise OSError(f"Не удалось сохранить снимок {screenshot}")
            assert [status for status, _ in observed] == [
                DashboardStatus.LOADING, DashboardStatus.READY, DashboardStatus.READY,
                DashboardStatus.STALE, DashboardStatus.ERROR, DashboardStatus.LOADING, DashboardStatus.READY,
            ]
            assert observed[1][1][2] == ("Нет данных", "—")
            assert observed[2][1] == [
                ("Данные актуальны", "20 / 50"), ("Данные актуальны", "19 / 31"),
                ("Данные актуальны", "18 / 11"),
            ]
            assert all(status == "Данные устарели" for status, _ in observed[3][1])
            assert observed[3][1] == observed[4][1]
            assert observed[-1][1] == observed[2][1]
            print("Dashboard fixture smoke passed: three platforms, missing values, stale data and reconnect.")
            result = 0
        except (AssertionError, OSError):
            traceback.print_exc()
        finally:
            window.close()
            app.quit()

    QTimer.singleShot(0, inspect)
    app.exec()
    return result
