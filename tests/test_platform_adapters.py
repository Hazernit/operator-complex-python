"""Check the same read-only interface and the complete original observations."""

import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from adapters import MockUAV, MockUGV, MockUSV, PlatformAdapter
from contracts.training_v1_adapters import from_dashboard_vehicle, to_dashboard_vehicle
from operator_stub.dashboard_v1 import DashboardV1Client, UpdateResult


ROOT = Path(__file__).resolve().parents[1]
LESSON = ROOT / "tests/integration/fixtures/dashboard_lesson.json"
SOURCES = {"uav": MockUAV, "ugv": MockUGV, "usv": MockUSV}


def read_lesson(source: PlatformAdapter) -> dict:
    return json.loads(source.read_recording())


class PlatformAdapterTests(unittest.TestCase):
    def test_substitution_preserves_every_original_observation_and_projection(self):
        lesson = json.loads(LESSON.read_bytes())
        original = lesson["snapshot"]["vehicles"] + [u["vehicle"] for u in lesson["updates"]]
        ids = set()
        streams = set()
        for name, factory in SOURCES.items():
            with self.subTest(source=name):
                source = factory()
                self.assertIsInstance(source, PlatformAdapter)
                self.assertEqual(source.platform_id, f"lesson-{name}")
                ids.add(source.platform_id)
                document = read_lesson(source)
                snapshot, updates = document["snapshot"], document["updates"]
                streams.add(snapshot["stream_id"])
                self.assertEqual(snapshot["sequence"], 0)
                self.assertEqual(len(snapshot["vehicles"]), 1)
                observations = snapshot["vehicles"] + [u["vehicle"] for u in updates]
                expected = [v for v in original if v["id"] == source.platform_id]
                self.assertEqual(json.dumps(observations, sort_keys=True), json.dumps(expected, sort_keys=True))
                client = DashboardV1Client()
                self.assertTrue(client.accept_snapshot(json.dumps(snapshot)))
                for update in updates:
                    self.assertEqual(client.receive(json.dumps(update)), UpdateResult.APPLIED)
                self.assertEqual(client.cursor.sequence, len(updates))
                for vehicle in observations:
                    data = from_dashboard_vehicle(vehicle, dataset_id=snapshot["stream_id"], scene_id="lesson")
                    self.assertEqual(to_dashboard_vehicle(data, scene_id="lesson"), vehicle)
        self.assertEqual(ids, {v["id"] for v in original})
        self.assertEqual(len(streams), len(SOURCES))

    def test_caller_cannot_change_later_reads_or_identity(self):
        for factory in SOURCES.values():
            with self.subTest(source=factory.__name__):
                source = factory()
                before = source.read_recording()
                self.assertIsInstance(before, bytes)
                read_lesson(source)["updates"][-1]["vehicle"]["position"]["x_m"] = 123
                with self.assertRaises(AttributeError):
                    source.platform_id = "another"
                self.assertEqual(source.read_recording(), before)
                self.assertEqual(factory().read_recording(), before)
                with patch.object(Path, "read_bytes", return_value=before.replace(b"\n", b"\r\n")):
                    self.assertEqual(source.read_recording(), before)

    def test_missing_corrupt_or_swapped_input_never_returns_a_partial_lesson(self):
        source = MockUAV()
        changed = source.read_recording().replace(b"18.5", b"18.6")
        for payload in (b"", b"{", b"{}", changed, source.read_recording()[:-3], MockUGV().read_recording()):
            with self.subTest(size=len(payload)), patch.object(Path, "read_bytes", return_value=payload):
                with self.assertRaises(ValueError):
                    source.read_recording()
        with patch.object(Path, "read_bytes", side_effect=FileNotFoundError):
            with self.assertRaises(FileNotFoundError):
                source.read_recording()

    def test_standalone_cli_reads_only_the_requested_fixture_without_site_packages(self):
        for name, factory in SOURCES.items():
            with self.subTest(source=name):
                run = subprocess.run([sys.executable, "-B", "-S", "-m", "adapters", name],
                                     cwd=ROOT, capture_output=True, timeout=15, check=True)
                self.assertEqual(run.stdout, factory().read_recording())
                self.assertEqual(run.stderr, b"")
        bad = subprocess.run([sys.executable, "-B", "-S", "-m", "adapters", "../other"],
                             cwd=ROOT, capture_output=True, timeout=15)
        self.assertEqual(bad.returncode, 2)
        self.assertFalse(bad.stdout)

    def test_legacy_desktop_adapters_still_have_their_original_imports(self):
        from operator_stub.adapters import MockAdapter, RobotAdapter
        from operator_stub.adapters.base import RobotAdapter as OldBase
        from operator_stub.adapters.mock import MockAdapter as OldMock
        self.assertIs(MockAdapter, OldMock)
        self.assertIs(RobotAdapter, OldBase)
        for factory in SOURCES.values():
            self.assertNotIsInstance(factory(), RobotAdapter)
