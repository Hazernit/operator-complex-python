"""Просмотр учебной телеметрии в Qt на воспроизводимых локальных данных."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import traceback

from PySide6.QtCore import QTimer, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QHeaderView, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from operator_stub.dashboard_data import DashboardStatus, DashboardView
from operator_stub.dashboard_v1 import DashboardV1Client
from .design import STYLE
from operator_stub.models import TEST_DATA_SOURCE


STATUS_TEXT = {
    DashboardStatus.LOADING: "Загрузка данных",
    DashboardStatus.EMPTY: "Нет данных",
    DashboardStatus.READY: "Данные актуальны",
    DashboardStatus.STALE: "Данные устарели",
    DashboardStatus.DISCONNECTED: "Связь потеряна",
    DashboardStatus.ERROR: "Ошибка источника",
}


def _fixture_vehicle(
    object_id: str,
    label: str,
    observed_at: datetime | None = None,
    *,
    point: tuple[int, int] | None = None,
    heading: float | None = None,
    speed: float | None = None,
    battery: float | None = None,
    link: float | None = None,
) -> dict:
    return {
        "id": object_id,
        "label": label,
        "source": "fixture",
        "observed_at": observed_at.isoformat().replace("+00:00", "Z") if observed_at else None,
        "position": {"x_m": point[0], "y_m": point[1]} if point else None,
        "heading_deg": heading,
        "speed_mps": speed,
        "battery_pct": battery,
        "link_pct": link,
    }


def fixture_views(start: datetime) -> Iterator[DashboardView]:
    initial_at = start + timedelta(seconds=1)
    update_at = start + timedelta(seconds=2)
    uav = _fixture_vehicle(
        "fixture-uav", "БПЛА", initial_at, point=(18, 50), heading=90, speed=1.2, battery=85, link=90,
    )
    ugv = _fixture_vehicle(
        "fixture-ugv", "НРТК", initial_at, point=(18, 30), heading=45, speed=0, battery=76, link=88,
    )
    usv = _fixture_vehicle("fixture-usv", "БЭК")
    stream_id = "fixture-session"
    client = DashboardV1Client(source_label=f"{TEST_DATA_SOURCE} · локальные фикстуры")
    yield client.view(start)
    client.accept_snapshot(json.dumps({
        "schema_version": 1, "stream_id": stream_id, "sequence": 12, "vehicles": [uav, ugv, usv],
    }))
    yield client.view(initial_at)

    def vehicle_updates(at: datetime) -> list[dict]:
        return [
            _fixture_vehicle(
                "fixture-uav", "БПЛА", at, point=(20, 50), heading=90, speed=2, battery=85, link=90,
            ),
            _fixture_vehicle(
                "fixture-ugv", "НРТК", at, point=(19, 31), heading=45, speed=1, battery=76, link=88,
            ),
            _fixture_vehicle(
                "fixture-usv", "БЭК", at, point=(18, 11), heading=15, speed=0.8, battery=92, link=86,
            ),
        ]

    for sequence, vehicle in enumerate(vehicle_updates(update_at), start=13):
        client.receive(json.dumps({
            "schema_version": 1, "type": "vehicle_update", "stream_id": stream_id,
            "sequence": sequence, "vehicle": vehicle,
        }))
    yield client.view(update_at)

    stale_at = update_at + timedelta(seconds=3)
    yield client.view(stale_at)
    client.connection_lost("Связь с тестовым источником потеряна")
    yield client.view(stale_at + timedelta(seconds=1))
    client.begin_sync()
    yield client.view(stale_at + timedelta(seconds=2))
    restored_at = stale_at + timedelta(seconds=3)
    client.accept_snapshot(json.dumps({
        "schema_version": 1, "stream_id": stream_id, "sequence": 18, "vehicles": vehicle_updates(restored_at),
    }))
    yield client.view(restored_at)

    gap_at = restored_at + timedelta(seconds=1)
    client.receive(json.dumps({
        "schema_version": 1, "type": "vehicle_update", "stream_id": stream_id, "sequence": 20,
        "vehicle": _fixture_vehicle("fixture-uav", "БПЛА", gap_at, point=(30, 50)),
    }))
    yield client.view(gap_at)
    client.begin_sync()
    yield client.view(gap_at)

    resynced_at = gap_at + timedelta(seconds=1)
    vehicles = vehicle_updates(resynced_at)
    vehicles[0]["position"] = {"x_m": 31, "y_m": 50}
    client.accept_snapshot(json.dumps({
        "schema_version": 1, "stream_id": stream_id, "sequence": 20, "vehicles": vehicles,
    }))
    yield client.view(resynced_at)

    next_at = resynced_at + timedelta(seconds=1)
    client.receive(json.dumps({
        "schema_version": 1, "type": "vehicle_update", "stream_id": stream_id, "sequence": 21,
        "vehicle": _fixture_vehicle(
            "fixture-uav", "БПЛА", next_at, point=(32, 50), heading=90, speed=2, battery=85, link=90,
        ),
    }))
    yield client.view(next_at)


def _number(value: float | None) -> str:
    return "—" if value is None else f"{value:g}"


class DashboardFixtureWindow(QWidget):
    view_changed = Signal(object)

    def __init__(self, *, live: bool = False) -> None:
        super().__init__()
        self.setWindowTitle("Оператор · Учебная телеметрия")
        self.setObjectName("workspace")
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
        self.status.setObjectName("commandStatus")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.source)
        layout.addWidget(self.status)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ("Платформа", "Состояние", "X / Y, м", "Курс, °", "Скорость, м/с", "Заряд, %", "Связь, %"),
        )
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        status_width = max(self.table.fontMetrics().horizontalAdvance(text) for text in STATUS_TEXT.values())
        self.table.setColumnWidth(1, status_width + 28)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        if not live:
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
            observed.append((view.status, rows, window.status.text()))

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
            assert [status for status, _, _ in observed] == [
                DashboardStatus.LOADING, DashboardStatus.READY, DashboardStatus.READY,
                DashboardStatus.STALE, DashboardStatus.DISCONNECTED,
                DashboardStatus.LOADING, DashboardStatus.READY,
                DashboardStatus.DISCONNECTED, DashboardStatus.LOADING,
                DashboardStatus.READY, DashboardStatus.READY,
            ]
            assert observed[1][1][2] == ("Нет данных", "—")
            assert observed[2][1] == [
                ("Данные актуальны", "20 / 50"), ("Данные актуальны", "19 / 31"),
                ("Данные актуальны", "18 / 11"),
            ]
            assert all(status == "Данные устарели" for status, _ in observed[3][1])
            assert observed[3][1] == observed[4][1]
            assert observed[6][1] == observed[2][1]
            assert observed[7][2] == "Пропущено обновление учебных данных"
            assert observed[7][1] == observed[8][1] == observed[3][1]
            assert observed[9][1] == [("Данные актуальны", "31 / 50"), *observed[2][1][1:]]
            assert observed[10][1] == [("Данные актуальны", "32 / 50"), *observed[2][1][1:]]
            print("Dashboard v1 fixture smoke passed: missing values, staleness, reconnect, sequence gap and resync.")
            result = 0
        except (AssertionError, OSError):
            traceback.print_exc()
        finally:
            window.close()
            app.quit()

    QTimer.singleShot(0, inspect)
    app.exec()
    return result
