"""Опциональный прогон с реальным Gazebo Harmonic на Linux."""

import json
import os
import signal
import subprocess
from time import monotonic

import pytest
from PySide6.QtCore import QProcess, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from websockets.sync.client import connect

from operator_stub.ui import OperatorWindow


def wait_for(predicate, timeout=16):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        if predicate():
            return
        QTest.qWait(60)
    raise AssertionError("Истёк срок ожидания состояния занятия")


def expect_group_closed(page, group):
    wait_for(lambda: page._process.state() == QProcess.ProcessState.NotRunning, timeout=5)
    with pytest.raises(ProcessLookupError):
        os.killpg(group, 0)


def test_desktop_runs_real_pendulum_three_times():
    print(subprocess.check_output(["gz", "sim", "--force-version", "8", "--versions"], text=True).strip())
    app = QApplication.instance() or QApplication([])
    window = OperatorWindow()
    window.show()
    sessions = set()
    try:
        for cycle in range(3):
            QTest.mouseClick(window.section_buttons["simulation"], Qt.MouseButton.LeftButton)
            QTest.mouseClick(window.gazebo_lesson_button, Qt.MouseButton.LeftButton)
            page = window._gazebo_page
            journal = page.journal
            first_row = journal.rowCount()

            def events():
                return [journal.item(row).data(Qt.ItemDataRole.UserRole)
                        for row in range(first_row, journal.rowCount())]

            QTest.mouseClick(page.launch_button, Qt.MouseButton.LeftButton)
            readings = []

            def observe_motion():
                if page._failure or page._process.state() == QProcess.ProcessState.NotRunning:
                    raise AssertionError(f"{page.status.text()}\n{page._stderr}")
                if page.track.x_m is not None:
                    readings.append(page.track.x_m)
                return len(readings) >= 5 and min(readings) < -0.2 and max(readings) > 0.2

            wait_for(observe_motion)
            QTest.mouseClick(window.section_buttons["simulation"], Qt.MouseButton.LeftButton)
            assert window.pages.currentWidget() is page and page.session_active
            assert events() == ["start", "first_reading"]
            assert page._stream_live and "подключён" in window.backend_status.text()
            assert page.history.samples[-1] == page.track.x_m
            assert page.history.cursor == page._client.cursor
            cursor = page._client.cursor
            assert cursor.schema_version == 2 and cursor.stream_id not in sessions
            sessions.add(cursor.stream_id)
            group = page._group
            print(f"Цикл {cycle + 1}, X от {min(readings):+.3f} до {max(readings):+.3f} м")

            if cycle == 0:
                # Check that the same source also publishes live WS frames over Dashboard v2.
                with connect(f"ws://127.0.0.1:{page._port}{cursor.subscription_path}", proxy=None) as feed:
                    update = json.loads(feed.recv(timeout=3))
                assert update["schema_version"] == 2
                assert update["stream_id"] == cursor.stream_id
                assert update["sequence"] == cursor.sequence + 1
                assert update["vehicle"]["source"] == "simulation"

                owned = os.pidfd_open(group)
                try:
                    signal.pidfd_send_signal(owned, signal.SIGSTOP)
                    try:
                        wait_for(lambda: "потеряна" in page.status.text(), timeout=4)
                        assert page.track.x_m is None
                        assert not page._stream_live and page.history.samples[-1] is None
                        assert "нет данных" in window.gazebo_status.text()
                        QTest.qWait(900)
                        assert events() == ["start", "first_reading", "lost"]
                    finally:
                        signal.pidfd_send_signal(owned, signal.SIGCONT)
                finally:
                    os.close(owned)
                wait_for(lambda: page.track.x_m is not None, timeout=4)
                assert page._client.cursor.stream_id == cursor.stream_id
                assert page._stream_live and page.history.samples[-1] == page.track.x_m
                assert events() == ["start", "first_reading", "lost", "recovered"]
                QTest.mouseClick(page.stop_button, Qt.MouseButton.LeftButton)
                window._close_gazebo_lesson()
            elif cycle == 1:
                QTest.mouseClick(window.section_buttons["desktop"], Qt.MouseButton.LeftButton)
            else:
                window.close()
            expect_group_closed(page, group)
            assert page.track.x_m is None
            expected = ["start", "first_reading"]
            if cycle == 0:
                expected += ["lost", "recovered"]
            assert events() == [*expected, "stopped"]
            assert window.simulation_page.journal_view.model() is journal
    finally:
        window.close()
        app.processEvents()
