"""Opt-in Linux check for a real bridge failure and process cleanup."""

import os
from pathlib import Path
import signal

from PySide6.QtWidgets import QApplication

from gazebo_pendulum_smoke import expect_group_closed, wait_for
from operator_stub.ui import OperatorWindow


def test_bridge_exit_stops_owned_lesson_and_allows_restart(monkeypatch):
    monkeypatch.setenv("OPERATOR_PENDULUM_TRANSPORT", "ros2")
    app = QApplication.instance() or QApplication([])
    window = OperatorWindow()
    window.show()
    try:
        window.gazebo_lesson_button.click()
        page = window._gazebo_page
        page.launch_button.click()
        wait_for(lambda: page.track.x_m is not None)
        first = page._client.cursor.stream_id
        group = page._group
        # Only the bridge child of this test's provider may be interrupted.
        children = Path(f"/proc/{group}/task/{group}/children").read_text().split()
        bridge, = (int(pid) for pid in children if Path(f"/proc/{pid}/exe").readlink().name == "parameter_bridge")
        handle = os.pidfd_open(bridge)
        try:
            assert os.getpgid(bridge) == group
            assert f"/operator/lesson_{first}/odometry".encode() in Path(f"/proc/{bridge}/cmdline").read_bytes()
            signal.pidfd_send_signal(handle, signal.SIGTERM)
        finally:
            os.close(handle)
        expect_group_closed(page, group)
        assert page.track.x_m is None and "ros_gz_bridge" in page.status.text()
        print(page.status.text())
        page.launch_button.click()
        wait_for(lambda: page.track.x_m is not None)
        assert first != page._client.cursor.stream_id
        second_group = page._group
        window.close()
        expect_group_closed(page, second_group)
        print("Новая сессия ROS 2 получила данные. Обе группы процессов завершены.")
    finally:
        window.close()
        app.processEvents()
