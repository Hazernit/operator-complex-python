"""Protocol and workspace tests without loading a simulator or platform adapters."""
from io import BytesIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication, QFileDialog

from operator_stub.fleet_session import Stream
from operator_stub.ui import OperatorWindow


STARTING = dict(type="starting", session_id="study", schema_version=1, source="simulation",
                models=[{"id": "uav"}])
READY = dict(type="ready", session_id="study")
VEHICLE = dict(id="uav", name="Аэросъёмка", sensor="altimeter", unit="м",
               x_m=1., y_m=0., z_m=2., speed_mps=.3, value=2.)
FRAME = dict(type="frame", sequence=1, session_id="study", sim_time_s=.5, vehicles=[VEHICLE])


class FleetProtocolTests(unittest.TestCase):
    def setUp(self):
        self.stream = Stream()
        self.start, self.ready, self.vehicle, self.frame = STARTING, READY, VEHICLE, FRAME

    def test_require_simulated_source_and_strict_order(self):
        for event in (self.ready, self.frame, self.start | {"source": "other"},
                      self.start | {"models": [{"id": "uav"}] * 2}, self.start | {"models": [{"id": "remote"}]}):
            with self.assertRaises(ValueError):
                self.stream.accept(event)
        self.stream.accept(self.start)
        with self.assertRaises(ValueError):
            self.stream.accept(self.frame)
        self.stream.accept(self.ready)
        for override in ({"sequence": True}, {"session_id": "other"}, {"sequence": 2},
                         {"vehicles": []}, {"sim_time_s": float("inf")}):
            with self.assertRaises(ValueError):
                self.stream.accept(self.frame | override)
        self.assertEqual(self.stream.sequence, 0)
        self.stream.accept(self.frame)
        for event in (self.frame, self.frame | {"sequence": 2}):
            with self.assertRaises(ValueError):
                self.stream.accept(event)
        self.stream.accept(dict(type="stopped", session_id="study"))
        with self.assertRaises(ValueError):
            self.stream.accept(self.ready)

    def test_reject_bad_sensor_or_nonfinite_pose_without_advancing(self):
        self.stream.accept(self.start)
        self.stream.accept(self.ready)
        for change in ({"unit": "ft"}, {"sensor": "imu"}, {"id": "ugv"}, {"x_m": True},
                       {"z_m": float("nan")}, {"speed_mps": "0"}):
            with self.assertRaises(ValueError):
                self.stream.accept(self.frame | {"vehicles": [self.vehicle | change]})
        self.assertEqual(self.stream.accept(self.frame), "frame")


class FleetNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        dist = patch("frontend.desktop.recordings_panel.recordings_dist", return_value=Path(folder.name))
        dist.start()
        self.addCleanup(dist.stop)
        self.window = OperatorWindow()
        self.addCleanup(self.window.close)
        self.window.timer.stop()
        self.window.show()
        self.window._set_section("simulation")
        self.window.simulation_page.fleet_button.click()
        self.page = self.window._fleet_page

    def test_open_never_launches_and_stop_does_not_change_mock(self):
        self.assertFalse(self.page.session.active)
        self.assertIs(self.window.pages.currentWidget(), self.page)
        with patch.object(self.window, "_call") as call, patch.object(self.page.session, "stop") as stop:
            self.window.workspace_stop.click()
            stop.assert_called_once()
            call.assert_not_called()
        self.page.back.click()
        self.assertEqual(self.window._active_section, "desktop")
        self.assertIs(self.window.pages.currentWidget(), self.window.native_page)

    def test_missing_dependency_preserves_retry_and_journal(self):
        with patch("operator_stub.fleet_session.LESSON", Path("missing-test-directory")):
            self.page.start_button.click()
        self.assertTrue(self.page.start_button.isEnabled())
        self.assertFalse(self.page.session.active)
        self.assertEqual(self.page.status.text(), "Ошибка")
        self.assertEqual(self.page.values["Данные"].text(), "Нет показаний")
        self.assertGreaterEqual(self.window.simulation_page.journal.rowCount(), 2)
        self.assertTrue(self.page.models.isEnabled())

    def receive_session_events(self, *events):
        lines = b"".join((json.dumps(event) + "\n").encode() for event in events)
        output = BytesIO(lines)
        process = Mock()
        process.canReadLine.side_effect = lambda: output.tell() < len(lines)
        process.readLine.side_effect = output.readline
        process.bytesAvailable.return_value = 0
        process.state.return_value = QProcess.ProcessState.NotRunning
        with patch.object(self.page.session, "process", process):
            self.page.session._receive()

    def test_premature_pause_or_resume_cannot_make_live_gazebo_ready(self):
        session = self.page.session
        first_frames = []
        live_status = []
        session.first_frame.connect(lambda: first_frames.append(True))
        self.page.live_changed.connect(live_status.append)
        for kind in ("paused", "resumed"):
            with self.subTest(kind=kind):
                session.active = True
                session.failure = ""
                session.stream = Stream()
                self.receive_session_events(STARTING, READY, dict(type=kind, session_id="study"))
                self.assertEqual("Ошибка", self.page.status.text())
                self.assertEqual("Gazebo · нет данных", self.window.gazebo_status.text())
                self.assertIn("до первого измерения", self.page.hint.text())
                self.assertFalse(session.active)
                self.assertFalse(session.paused)
        self.assertEqual([], first_frames)
        self.assertNotIn(True, live_status)

    def test_pause_and_resume_after_a_valid_measurement(self):
        session = self.page.session
        first_frame = Mock()
        session.first_frame.connect(first_frame)
        session.active = True
        self.addCleanup(setattr, session, "active", False)
        self.receive_session_events(STARTING, READY, FRAME, dict(type="paused", session_id="study"))
        first_frame.assert_called_once_with()
        self.assertTrue(session.paused)
        self.assertEqual("Пауза", self.page.status.text())
        self.receive_session_events(dict(type="resumed", session_id="study"))
        self.assertFalse(session.paused)
        self.assertEqual("", session.failure)
        self.assertEqual("Поступают данные", self.page.status.text())

    def test_explicit_gap_breaks_only_affected_trail_and_logs_transitions_once(self):
        page = self.page
        good = dict(id="uav", name="Аэросъёмка", status="valid", x_m=1., y_m=1., z_m=2.,
                    speed_mps=.3, value=2., unit="м", observed_at_s=1.)
        rover = dict(good, id="ugv", name="Робот", unit="°/с")
        gap = dict(good, status="stale", x_m=None, y_m=None, z_m=None, value=None, speed_mps=None)

        def publish(seq, uav):
            page._frame(dict(sequence=seq, sim_time_s=seq, vehicles=[uav, dict(rover, x_m=seq)]))

        publish(1, good)
        publish(2, gap)
        count = page.journal.rowCount()
        publish(3, gap)
        self.assertEqual(count, page.journal.rowCount())
        self.assertIn("устарели", page.readings["uav"].text())
        self.assertNotIn("м/с", page.readings["uav"].text())
        self.assertEqual("Доступно 1 из 2", page.status.text())
        self.assertEqual([(1., 1., 2.), None], list(page.plot.points["uav"]))
        publish(4, dict(good, x_m=4., observed_at_s=4.))
        self.assertEqual(count + 1, page.journal.rowCount())
        self.assertEqual([(1., 1., 2.), None, (4., 1., 2.)], list(page.plot.points["uav"]))
        self.assertEqual([1, 2, 3, 4], [p[0] for p in page.plot.points["ugv"]])
        self.assertEqual("Поступают данные", page.status.text())
        page._clear_data()
        self.assertFalse(any(page.plot.points.values()))
        publish(5, dict(gap, status="missing", observed_at_s=None))
        self.assertIn("нет измерений", page.readings["uav"].text())
        self.assertFalse(page.plot.points["uav"])

    def finish_recording(self, sid, frames=1):
        stream = self.page.session.stream
        stream.session, stream.sequence, stream.ended = sid, frames, True
        self.page._state("idle", "Завершено")

    def test_suggest_last_recording_only_after_confirmation(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(
            QFileDialog, "getOpenFileName", return_value=("", "")
        ) as choose, patch("frontend.desktop.fleet_replay.ReplayDialog") as dialog:
            self.page.folder = Path(folder)
            sid = "a" * 32
            path = self.page.folder / f"harbor-{sid}.jsonl"
            path.touch()
            self.finish_recording(sid)
            self.assertIn(path.name, self.page.hint.text())
            self.assertIn(path.name, self.page.journal.item(self.page.journal.rowCount()-1).text())
            self.page.replay.click()
            self.assertEqual(choose.call_args.args[2], str(path))
            dialog.assert_not_called()
            path.unlink()
            self.page.replay.click()
            self.assertEqual(choose.call_args.args[2], folder)
            self.finish_recording(sid)
            self.assertIn("не найден", self.page.hint.text())

    def test_no_old_suggestion_on_retry_error_or_empty_session(self):
        with tempfile.TemporaryDirectory() as folder:
            self.page.folder = Path(folder)
            sid = "c" * 32
            path = self.page.folder / f"harbor-{sid}.jsonl"
            path.touch()
            for state in ("starting", "error"):
                self.finish_recording(sid)
                self.assertEqual(self.page.last_recording, path)
                self.page._state(state, state)
                self.assertIsNone(self.page.last_recording)
            self.finish_recording(sid, frames=0)
            self.assertIsNone(self.page.last_recording)
            self.finish_recording("../other")
            self.assertIsNone(self.page.last_recording)

    def test_replay_opens_in_lesson_folder_and_is_disabled_during_a_live_run(self):
        with patch("operator_stub.fleet_replay.open_replay") as open_file:
            self.page.replay.click()
            open_file.assert_called_once_with(self.page, self.page.folder)
            self.page._buttons(True)
            self.assertFalse(self.page.replay.isEnabled())
            self.page.replay.click()
            self.assertEqual(open_file.call_count, 1)


class ObservationValidationTests(unittest.TestCase):
    def setUp(self):
        self.stream = Stream()
        self.stream.accept(dict(type="starting", session_id="study", schema_version=1,
                                observation_policy="partial-v1", source="simulation",
                                models=[{"id": "uav"}, {"id": "ugv"}]))
        self.stream.accept(dict(type="ready", session_id="study"))
        self.air = dict(id="uav", name="Аэросъёмка", sensor="altimeter", unit="м", status="valid",
                        x_m=1., y_m=0., z_m=2., speed_mps=.3, value=2., observed_at_s=1.)
        self.land = dict(id="ugv", name="Робот", sensor="imu", unit="°/с", status="missing",
                         x_m=None, y_m=None, z_m=None, speed_mps=None, value=None, observed_at_s=None)

    def publish(self, seq, rows):
        return self.stream.accept(dict(type="frame", sequence=seq, session_id="study",
                                       sim_time_s=float(seq), vehicles=rows))

    def test_reject_mismatch_atomically_and_verify_summary(self):
        for bad in (dict(self.land, observed_at_s=0.), dict(self.land, status="stale"),
                    dict(self.land, x_m=0.), dict(self.land, status="unknown"), {},
                    {k: v for k, v in self.land.items() if k != "value"}, None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.publish(1, [self.air, bad])
            self.assertEqual((0, {}, 0), (self.stream.sequence, self.stream.observed, self.stream.partial_frames))
        self.assertEqual(self.publish(1, [self.air, self.land]), "frame")
        stale = dict(self.land, id="uav", name=self.air["name"], sensor="altimeter", unit="м",
                     status="stale", observed_at_s=1.)
        for change in ({"observed_at_s": 0.}, {"observed_at_s": True}, {"status": "missing"},
                       {"value": 2.}, {"status": "valid", "observed_at_s": 2.}):
            with self.assertRaises(ValueError):
                self.publish(2, [stale | change, self.land])
        self.publish(2, [stale, self.land])
        self.publish(3, [dict(self.air, observed_at_s=3.), self.land])
        final = dict(type="stopped", session_id="study", frames=3, partial_frames=3)
        for override in ({"frames": 2}, {"partial_frames": 4}, {"frames": False}):
            with self.assertRaises(ValueError):
                self.stream.accept(final | override)
            self.assertFalse(self.stream.ended)
        self.assertEqual(self.stream.accept(final), "stopped")

    def test_no_readiness_without_a_valid_pair_or_consistent_time(self):
        for change in ({"status": "missing", "observed_at_s": None, "x_m": None, "y_m": None,
                        "z_m": None, "speed_mps": None, "value": None},
                       {"observed_at_s": 1.01}, {"observed_at_s": True}, {"speed_mps": -1}):
            with self.assertRaises(ValueError):
                self.publish(1, [self.air | change, self.land])
