"""Read-only journal regression checks for the future Manual review (#196)."""
import codecs
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from operator_stub.lesson_recording import read_lesson


def _events(session_id="lesson-a", value=12):
    """One local synthetic lesson with a single valid observation."""
    return [
        dict(type="starting", session_id=session_id, source="simulation",
             schema_version=1, observation_policy="partial-v1",
             models=[dict(id="ugv", name="Учебная модель")], transport="gazebo"),
        dict(type="ready", session_id=session_id),
        dict(type="frame", session_id=session_id, sequence=1, sim_time_s=0.1,
             vehicles=[dict(id="ugv", name="Учебная модель", sensor="imu",
                            unit="°/с", status="valid", observed_at_s=0.1,
                            x_m=0, y_m=0, z_m=0, speed_mps=0, value=value)]),
        dict(type="stopped", session_id=session_id, frames=1,
             partial_frames=0, reason="stop"),
    ]


def _encode(events, separator="\n", bom=False):
    data = separator.join(json.dumps(event, ensure_ascii=False) for event in events)
    return (codecs.BOM_UTF8 if bom else b"") + data.encode("utf-8")


class LessonRecordingIntegrityTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "Учебная запись.jsonl"

    def assert_source_unchanged(self, original):
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(),
                         hashlib.sha256(original).hexdigest())

    def test_repeated_read_preserves_bom_crlf_and_no_final_newline(self):
        original = _encode(_events(), separator="\r\n", bom=True)
        self.path.write_bytes(original)

        first = read_lesson(self.path)
        self.assert_source_unchanged(original)
        second = read_lesson(self.path)

        self.assertTrue(first.complete)
        self.assertEqual(first, second)
        self.assertEqual(first.digest, hashlib.sha256(original).hexdigest())
        self.assertEqual(first.tracks["ugv"][0].value, 12)
        self.assert_source_unchanged(original)

    def test_same_events_with_different_bytes_have_different_source_hashes(self):
        plain = _encode(_events())
        other = _encode(_events(), separator="\r\n", bom=True)
        self.path.write_bytes(plain)
        first = read_lesson(self.path)
        self.assert_source_unchanged(plain)

        self.path.write_bytes(other)
        second = read_lesson(self.path)

        self.assertEqual(first.tracks, second.tracks)
        self.assertEqual(first.times, second.times)
        self.assertEqual(first.digest, hashlib.sha256(plain).hexdigest())
        self.assertEqual(second.digest, hashlib.sha256(other).hexdigest())
        self.assertNotEqual(first.digest, second.digest)
        self.assert_source_unchanged(other)

    def test_truncated_tail_is_included_in_digest_and_left_untouched(self):
        original = _encode(_events()[:-1], bom=True) + b'\n{"type":"frame"'
        self.path.write_bytes(original)

        lesson = read_lesson(self.path)

        self.assertTrue(lesson.truncated)
        self.assertFalse(lesson.complete)
        self.assertEqual(len(lesson.times), 1)
        self.assertEqual(lesson.digest, hashlib.sha256(original).hexdigest())
        self.assert_source_unchanged(original)

    def test_invalid_middle_line_does_not_repair_or_rewrite_source(self):
        events = _events()
        original = (_encode(events[:2]) + b'\n{"broken":}\n'
                    + _encode(events[2:]))
        self.path.write_bytes(original)

        with self.assertRaises(ValueError):
            read_lesson(self.path)

        self.assert_source_unchanged(original)

    def test_reopening_replaced_source_does_not_return_stale_data(self):
        first_bytes = _encode(_events(session_id="lesson-a", value=12))
        self.path.write_bytes(first_bytes)
        first = read_lesson(self.path)
        self.assert_source_unchanged(first_bytes)

        second_bytes = _encode(_events(session_id="lesson-b", value=34))
        self.path.write_bytes(second_bytes)
        second = read_lesson(self.path)

        self.assertNotEqual(first.digest, second.digest)
        self.assertEqual(second.digest, hashlib.sha256(second_bytes).hexdigest())
        self.assertEqual(first.tracks["ugv"][0].value, 12)
        self.assertEqual(second.tracks["ugv"][0].value, 34)
        self.assert_source_unchanged(second_bytes)


if __name__ == "__main__":
    unittest.main()
