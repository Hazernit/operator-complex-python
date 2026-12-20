"""Offline and failure cases for the fixed, real Waffle recording. No ROS imports needed."""

import copy
from contextlib import contextmanager
import errno
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from simulation.gazebo import tb3_recording as tb3


ROOT = Path(__file__).resolve().parents[2]
FIXED = ROOT / "docs/qa/gazebo-5-50/waffle.json"


class TurtleBotRecordingTests(unittest.TestCase):
    def setUp(self):
        self.data = tb3.read(FIXED)

    def test_exact_capture_and_independent_clocks(self):
        rows = list(tb3.training_documents(self.data))
        odom = {row["time_ns"]: row for row in self.data["topics"]["/odom"]}
        scan = {row["time_ns"]: row for row in self.data["topics"]["/scan"]}
        self.assertEqual([row["origin"]["time_ns"] for row in rows], sorted(odom.keys() | scan.keys()))
        self.assertEqual(len({row["dataset_id"] for row in rows}), 1)
        for row in rows:
            stamp = row["origin"]["time_ns"]
            self.assertEqual(row["source"], "recording")
            self.assertEqual(row["origin"]["source"], "simulation")
            self.assertIsNone(row["observed_at"])
            self.assertIsNone(row["heading_deg"])
            self.assertEqual(row["position"] is None, stamp not in odom)
            self.assertEqual(row["speed_mps"] is None, stamp not in odom)
            self.assertEqual(row["ranges"] is None, stamp not in scan)
            if stamp in scan:
                self.assertEqual([r["range_m"] for r in row["ranges"]], scan[stamp]["ranges_m"])

    def test_timestamp_match_and_no_return(self):
        odom = self.data["topics"]["/odom"][0]
        scan = self.data["topics"]["/scan"][0]
        scan["time_ns"] = odom["time_ns"] = 0
        odom.update(vx_mps=-3, vy_mps=4, x_m=0.0, y_m=0.0)
        scan["ranges_m"][0] = None
        first = next(tb3.training_documents(self.data))
        self.assertEqual(first["elapsed_s"], 0)
        self.assertEqual(first["position"], {"x_m": 0.0, "y_m": 0.0})
        self.assertEqual(first["speed_mps"], 5)
        self.assertIsNone(first["ranges"][0]["range_m"])
        self.assertEqual(first["ranges"][0]["fov_deg"], 0)

    def test_wrong_identity_partial_capture_and_unknown_fields(self):
        for key in tb3.IDENTITY:
            with self.subTest(key=key), self.assertRaises(ValueError):
                tb3.validate(self.data | {key: "other"})
        with self.assertRaises(ValueError):
            tb3.validate(self.data | {"topics": {}})
        for topic in tb3.TOPICS:
            for field, value in (("frame", "other"), ("time_ns", True), ("time_ns", 0), ("extra", 0)):
                data = copy.deepcopy(self.data)
                data["topics"][topic][1][field] = value
                with self.subTest(topic=topic, field=field), self.assertRaises(ValueError):
                    tb3.validate(data)
            data["topics"][topic].pop()
            with self.assertRaises(ValueError):
                tb3.validate(data)

    def test_invalid_ranges_and_non_finite_measurements(self):
        for field, value in (("ranges_m", []), ("ranges_m", [None] * 360),
                             ("ranges_m", [21.0] * 360), ("ranges_m", [True] * 360),
                             ("angle_step_rad", float("nan")), ("max_m", 25)):
            data = copy.deepcopy(self.data)
            data["topics"]["/scan"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                tb3.validate(data)
        for topic, key, value in (("/odom", "vx_mps", float("inf")), ("/odom", "child", "map"),
                                  ("/joint_states", "wheel_rad", {}), ("/imu", "az_mps2", True)):
            data = copy.deepcopy(self.data)
            data["topics"][topic][0][key] = value
            with self.subTest(topic=topic), self.assertRaises(ValueError):
                tb3.validate(data)

    def test_refuse_external_interfaces_before_importing_ros(self):
        with patch.object(tb3.socket, "if_nameindex", return_value=[(1, "lo"), (2, "eth0")]):
            with self.assertRaisesRegex(RuntimeError, "только с lo"):
                tb3.record(FIXED, None)

    def test_refuse_wrong_sdf_before_importing_ros(self):
        with patch.object(tb3.socket, "if_nameindex", return_value=[(1, "lo")]):
            with self.assertRaisesRegex(RuntimeError, "SDF"):
                tb3.record(FIXED, None)

    def test_bounded_input_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "data.json"
            tb3.save(self.data, path)
            previous = path.read_bytes()
            with self.assertRaises(FileExistsError):
                tb3.save(self.data, path)
            self.assertEqual(previous, path.read_bytes())
            for content in (b'{"source":"simulation",' + previous[1:], previous[:-10], b" " * (tb3.LIMIT + 1)):
                path.write_bytes(content)
                with self.assertRaises(ValueError):
                    tb3.read(path)

    def test_failed_write_allows_retry_with_the_same_name(self):
        open_descriptor = os.fdopen

        @contextmanager
        def interrupted_output(descriptor, mode):
            with open_descriptor(descriptor, mode) as output:
                # Leave bytes on disk, then fail while the output is closing.
                output.write(b'{"incomplete":')
                yield output
                raise OSError(errno.ENOSPC, "test write failure")

        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "recording.json"
            with patch.object(tb3.os, "fdopen", interrupted_output):
                with self.assertRaises(OSError) as exc:
                    tb3.save(self.data, path)
                self.assertEqual(exc.exception.errno, errno.ENOSPC)
                self.assertFalse(path.exists())
            tb3.save(self.data, path)
            self.assertEqual(tb3.read(path), self.data)

    def test_offline_cli_without_site_packages(self):
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / "training.jsonl"
            cmd = [sys.executable, "-I", "-S", str(Path(tb3.__file__)), str(FIXED), "--training-v1", str(output)]
            subprocess.run(cmd, check=True, capture_output=True)
            rows = [json.loads(row) for row in output.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(rows, list(tb3.training_documents(self.data)))
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)

    def test_redirected_cli_preserves_russian_text_on_legacy_code_pages(self):
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / "учебная запись.jsonl"
            env = dict(os.environ, PYTHONIOENCODING="cp1252:strict")
            cmd = [sys.executable, "-S", str(Path(tb3.__file__)), str(FIXED), "--training-v1", str(output)]
            success = subprocess.run(cmd, env=env, capture_output=True, check=True)
            self.assertIn("Учебная телеметрия v1", success.stdout.decode("utf-8"))
            before = output.read_bytes()
            self.assertEqual([json.loads(row) for row in before.splitlines()], list(tb3.training_documents(self.data)))
            repeated = subprocess.run(cmd, env=env, capture_output=True)
            self.assertNotEqual(repeated.returncode, 0)
            self.assertIn("Проверка записи не пройдена", repeated.stderr.decode("utf-8"))
            self.assertEqual(output.read_bytes(), before)
