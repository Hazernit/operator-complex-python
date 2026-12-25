"""Replay accepts only validated local journal events, including old, partial and interrupted lessons."""
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QFileDialog
from operator_stub.fleet_replay import ReplayDialog, open_replay
from operator_stub.lesson_recording import read_lesson
from operator_stub.panels import RecordingsPanel
from operator_stub.sensor_data import load_recording
from tests.qt_wait import wait_until


def journal():
    rows = [
        dict(id="uav", name="Аэросъёмка", sensor="altimeter", unit="м"),
        dict(id="ugv", name="Робот", sensor="imu", unit="°/с"),
    ]
    events = [dict(type="starting", source="simulation", schema_version=1, observation_policy="partial-v1",
                   models=[dict(id=v["id"], name=v["name"]) for v in rows], transport="ros2",
                   result_path="../../ignore.jsonl"), dict(type="ready")]
    for index, pair in enumerate([("valid", "missing"), ("valid", "valid"), ("stale", "valid"),
                                  ("valid", "valid")], 1):
        values = []
        for v, state in zip(rows, pair):
            point = [index*3, index*4, 1, .2, index*2] if state == "valid" else [None]*5
            values.append(dict(v, status=state,
                               observed_at_s={"valid": index/10, "missing": None, "stale": .2}[state],
                               x_m=point[0], y_m=point[1], z_m=point[2], speed_mps=point[3], value=point[4]))
        events.append(dict(type="frame", sequence=index, sim_time_s=index/10, vehicles=values))
    events.append(dict(type="stopped", frames=4, partial_frames=2, reason="stop"))
    return [dict(e, session_id="study") for e in events]


class LessonFiles(unittest.TestCase):
    def test_txt_catalog_is_backed_by_actual_samples(self):
        root = Path(__file__).resolve().parents[1]
        for catalog in ("backend/demo-recordings.json", "frontend/web/src/data/demo-recordings.json"):
            for item in json.loads((root / catalog).read_text(encoding="utf-8"))["recordings"]:
                recording = load_recording(root / "examples" / item["file"])
                self.assertEqual(len(recording.frames), item["frameCount"])
                self.assertEqual(recording.duration_s, item["durationSeconds"])
                self.assertEqual({r.sensor for f in recording.frames for r in f.readings}, set(item["sensors"]))

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "Урок 1.jsonl"
        self.events = journal()

    def save(self, suffix=""):
        self.path.write_bytes(("\n".join(json.dumps(e) for e in self.events)+suffix).encode())

    def test_partial_points_do_not_add_distance_across_a_gap(self):
        self.save()
        lesson = read_lesson(self.path)
        self.assertTrue(lesson.complete)
        self.assertEqual(lesson.partial, 2)
        self.assertEqual([p.distance for p in lesson.tracks["uav"]], [0, 5, 5, 5])
        self.assertIsNone(lesson.tracks["ugv"][0].value)
        self.assertIsNone(lesson.tracks["uav"][2].xyz)
        self.assertEqual(lesson.digest, hashlib.sha256(self.path.read_bytes()).hexdigest())

    def test_legacy_journal_without_policy(self):
        del self.events[0]["observation_policy"]
        self.events[0]["models"] = self.events[0]["models"][:1]
        self.events = self.events[:4] + [dict(type="stopped", frames=2, reason="window_closed", session_id="study")]
        for event in self.events[2:-1]:
            event["vehicles"] = event["vehicles"][:1]
            del event["vehicles"][0]["status"], event["vehicles"][0]["observed_at_s"]
        self.save()
        lesson = read_lesson(self.path)
        self.assertTrue(lesson.complete)
        self.assertEqual(lesson.tracks["uav"][-1].observed, .2)

    def test_bad_final_metadata_does_not_replace_counted_values(self):
        self.events[-1].update(frames=8, partial_frames=4)
        self.save()
        lesson = read_lesson(self.path)
        self.assertFalse(lesson.complete)
        self.assertIn("Прочитано кадров 4, заявлено 8", lesson.summary)
        self.assertIn("С пропусками 2, заявлено 4", lesson.summary)

    def test_truncation_and_failure_are_labelled_and_never_rewrite_the_file(self):
        self.events.pop()
        self.save('\n{"type":"fram')
        unchanged = self.path.read_bytes()
        lesson = read_lesson(self.path)
        self.assertTrue(lesson.truncated)
        self.assertIn("оборвана", lesson.summary)
        self.assertEqual(self.path.read_bytes(), unchanged)
        self.events.extend([dict(type="error", session_id="study", message="<b>secret</b>"),
                            dict(type="stopped", session_id="study", reason="error", frames=4, partial_frames=2)])
        self.save()
        failed = read_lesson(self.path)
        self.assertIn("ошибка занятия", failed.summary)
        self.assertNotIn("secret", failed.summary)

    def test_invalid_input_does_not_reach_playback(self):
        for index, change in [(0, {"source": "other"}), (0, {"schema_version": True}),
                              (0, {"observation_policy": "v9"}), (2, {"sim_time_s": .3}),
                              (3, {"sequence": 1}), (3, {"sequence": 8}), (3, {"session_id": "other"}),
                              (4, {"vehicles": [None]}), (6, {"frames": False})]:
            with self.subTest(change=change):
                self.events = journal()
                self.events[index].update(change)
                self.save()
                with self.assertRaises(ValueError):
                    read_lesson(self.path)
        self.events = journal()
        self.events[4]["vehicles"][0]["value"] = 0
        self.save()
        with self.assertRaises(ValueError):
            read_lesson(self.path)
        for payload in [b"", b"[]", b"{}\n", b'{"a":1,"a":2}', b"x"*65537, b"[\xff]"]:
            self.path.write_bytes(payload)
            with self.assertRaises(ValueError):
                read_lesson(self.path)


class ReplayWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "Урок 1.jsonl"
        self.path.write_text("\n".join(json.dumps(e) for e in journal()), encoding="utf-8")
        self.dialog = ReplayDialog()
        self.addCleanup(self.dialog.close)
        self.dialog.show()
        self.dialog.load(self.path)
        self.assertTrue(wait_until(lambda: self.dialog.lesson is not None, timeout=5))

    def test_seek_pause_switch_restart_and_close(self):
        d = self.dialog
        self.assertEqual(d.scrub.maximum(), 3)
        d.models.setCurrentIndex(1)
        self.assertIn("Нет измерения", d.state.text())
        self.assertEqual(d.metrics[0][1].text(), "—")
        d.models.setCurrentIndex(0)
        d.next.click()
        d.next.click()
        self.assertIn("Устарело", d.state.text())
        self.assertEqual(d.metrics[-1][1].text(), "—")
        d.play.click()
        self.assertTrue(d.timer.isActive())
        d.play.click()
        self.assertFalse(d.timer.isActive())
        d.rate.setCurrentIndex(4)
        d.scrub.setValue(0)
        d.play.click()
        self.assertTrue(wait_until(lambda: d.scrub.value() == 3 and not d.timer.isActive(), timeout=3))
        d.play.click()
        self.assertLess(d.scrub.value(), 3)
        d.close()
        self.assertFalse(d.timer.isActive())

    def test_rounding_noise_does_not_span_the_entire_graph(self):
        graph = self.dialog.speed
        graph.series((1, 2, 3), (0.77, None, 0.77 + 1e-14), "Скорость", "#000000")
        low, high = graph.bounds
        self.assertAlmostEqual(low, 0.769)
        self.assertAlmostEqual(high, 0.771)
        self.assertLess(abs(graph._y(0.77) - graph._y(0.77 + 1e-14)), 1)

    def test_cancel_or_invalid_file_keeps_previous_journal(self):
        d = self.dialog
        old = d.lesson
        with patch.object(QFileDialog, "getOpenFileName", return_value=("", "")):
            d.choose.click()
            open_replay(d)
        self.assertIs(d.lesson, old)
        self.path.write_bytes(b"bad")
        d.load(self.path)
        self.assertTrue(wait_until(d.choose.isEnabled))
        self.assertIs(d.lesson, old)
        self.assertIn("не открыт", d.message.text())

    def test_history_prefers_desktop_directory_with_cli_fallback(self):
        with TemporaryDirectory() as tmp, patch(
            "frontend.desktop.fleet_replay.QStandardPaths.writableLocation", return_value=tmp
        ), patch.object(QFileDialog, "getOpenFileName", return_value=("", "")) as chooser:
            panel = RecordingsPanel()
            self.addCleanup(panel.close)
            panel.show_section("recordings")
            panel.replay.click()
            self.assertEqual(chooser.call_args.args[2], str(Path.home() / "OperatorComplex" / "lessons"))
            folder = Path(tmp) / "lessons"
            folder.mkdir()
            panel.replay.click()
            self.assertEqual(chooser.call_args.args[2], str(folder))

    def test_history_does_not_require_webengine_or_a_simulator(self):
        with patch("operator_stub.panels.open_replay") as replay, \
                patch("frontend.desktop.recordings_panel.recordings_dist", return_value=self.path.parent):
            panel = RecordingsPanel()
            self.addCleanup(panel.close)
            panel.show_section("recordings")
            self.assertFalse(panel.replay.isHidden())
            panel.replay.click()
            replay.assert_called_once_with(panel)
            panel.show_section("reports")
            self.assertTrue(panel.replay.isHidden())
