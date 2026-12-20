"""Portable catalogue, SDF and measurement checks. No simulator is started."""

from copy import deepcopy
import json
import math
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "simulation" / "gazebo"))
try:
    import fleet_lesson
    from fleet_scene import build_world, MAX_BYTES, read_catalog, validate_catalog
    from fleet_stream import configure, Measurements
finally:
    sys.path.pop(0)


class CatalogueTests(unittest.TestCase):
    def setUp(self):
        self.data = {"schema_version": 1, "models": read_catalog()}

    def test_select_known_models_without_reordering_the_catalogue(self):
        self.assertEqual(["uav", "usv"], [m["id"] for m in read_catalog(selected="usv,uav")])
        for arg in ("", "uav,uav", "uav,", "remote"):
            with self.subTest(arg=arg), self.assertRaises(ValueError):
                read_catalog(selected=arg)

    def test_extra_geometry_never_becomes_a_plugin_or_uri(self):
        model = self.data["models"][0]
        model["parts"] = [
            {"shape": shape, "size": size, "xyz": [0, 0, 0.25], "color": "#4488AA"}
            for shape, size in (("box", [0.1] * 3), ("sphere", [0.1]), ("cylinder", [0.1, 0.2]))
        ]
        root = ET.fromstring(build_world(validate_catalog(self.data)))
        self.assertEqual(["harbor", "uav", "ugv", "usv"], [m.get("name") for m in root.findall(".//model")])
        self.assertEqual(3, len(root.findall(".//plugin[@name='gz::sim::systems::OdometryPublisher']")))
        self.assertEqual(["altimeter", "imu", "magnetometer"], [s.get("type") for s in root.findall(".//sensor")])
        self.assertEqual("false", root.findtext(".//use_units_gauss"))
        for tag in ("mesh", "include", "uri"):
            self.assertFalse(root.findall(f".//{tag}"))

    def test_rejects_bad_catalogue(self):
        for key, value in (("schema_version", True), ("schema_version", 1.0), ("extra", ""),
                           ("models", []), ("models", [self.data["models"][0]] * 2)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_catalog({**self.data, key: value})

    def test_rejects_arbitrary_model_fields_and_values(self):
        for field, value in (("id", "my_remote"), ("color", "#fff"), ("name", ""),
                             ("name", "a" * 49), ("name", "<plugin>"), ("name", "A\nB"),
                             ("scale", math.inf), ("scale", True), ("scale", 2),
                             ("plugin", "arbitrary.so"), ("parts", [{}] * 13)):
            bad = deepcopy(self.data)
            bad["models"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_catalog(bad)

    def test_rejects_bad_dimensions_and_paths(self):
        part = {"shape": "box", "size": [0.1] * 3, "xyz": [0, 0, 0], "color": "#112233"}
        for field, value in (("shape", "mesh"), ("uri", "file:///tmp"), ("xyz", [0, 1, 0]),
                             ("xyz", [0, math.nan, 0]), ("size", [0.1]), ("size", [0, 0.1, 0.2])):
            self.data["models"][0]["parts"] = [{**part, field: value}]
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_catalog(self.data)

    def test_file_limits_duplicate_keys_and_invalid_encoding(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "lesson.json"
            path.write_text(json.dumps(self.data), encoding="utf-8")
            self.assertEqual(self.data["models"], read_catalog(path))
            for data in (b"\xff", b" " * (1 + MAX_BYTES), b'{"a":1,"a":2}', b"[" * 1600):
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    read_catalog(path)


class MeasurementTests(unittest.TestCase):
    def test_unique_local_partition_and_discovery(self):
        with patch.dict(os.environ, {"GZ_RELAY": "remote", "ROS_STATIC_PEERS": "remote",
                                     "ROS_DISCOVERY_SERVER": "remote"}):
            configure("ab" * 16)
            first = os.environ["GZ_PARTITION"]
            configure("cd" * 16)
            self.assertNotEqual(first, os.environ["GZ_PARTITION"])
            self.assertEqual("127.0.0.1", os.environ["GZ_IP"])
            self.assertEqual("LOCALHOST", os.environ["ROS_AUTOMATIC_DISCOVERY_RANGE"])
            self.assertFalse({"GZ_RELAY", "ROS_STATIC_PEERS", "ROS_DISCOVERY_SERVER"} & os.environ.keys())

    def test_exact_timestamp_join_and_monotonic_output(self):
        data = Measurements(read_catalog())
        for key in ("uav", "ugv", "usv"):
            data.add(100_000_000, (key, "odom"), (1, 2, 3, 0.1))
            data.add(200_000_000 if key == "uav" else 100_000_000, (key, "sensor"), (1,))
        self.assertIsNone(data.take())
        data.add(100_000_000, ("uav", "sensor"), (math.nan,))
        self.assertIsNone(data.take())
        data.add(100_000_000, ("uav", "sensor"), (3.0,))
        data.add(100_000_000, ("uav", "sensor"), (4.0,))
        frame = data.take()
        self.assertEqual(0.1, frame["sim_time_s"])
        self.assertEqual(3.0, frame["vehicles"][0]["value"])
        self.assertEqual(["м", "°/с", "мкТл"], [m["unit"] for m in frame["vehicles"]])
        data.add(0, ("uav", "sensor"), (2.0,))
        self.assertIsNone(data.take())
        self.assertNotIn(0, data.pending)

    def test_paused_clock_is_allowed_but_rewind_ends_the_session(self):
        data = Measurements(read_catalog())
        stats = SimpleNamespace(sim_time=SimpleNamespace(sec=10, nsec=1), paused=False)
        data.update_stats(stats)
        stats.paused = True
        data.update_stats(stats)
        self.assertTrue(data.paused)
        self.assertFalse(data.reset)
        stats.sim_time.sec = 0
        data.update_stats(stats)
        self.assertTrue(data.reset)

    def test_incomplete_frames_are_bounded(self):
        data = Measurements(read_catalog())
        for index in range(500):
            data.add(index, ("uav", "sensor"), (1.0,))
        self.assertLessEqual(len(data.pending), 40)
        self.assertIsNone(data.take())

    def test_ros_and_gazebo_normalize_simulation_time(self):
        data = Measurements(read_catalog(selected="uav"))
        point = SimpleNamespace(x=1.0, y=2.0, z=2.5)
        header = SimpleNamespace(stamp=SimpleNamespace(sec=1, nanosec=200_000_000))
        msg = SimpleNamespace(header=header, pose=SimpleNamespace(pose=SimpleNamespace(position=point)),
                              twist=SimpleNamespace(twist=SimpleNamespace(linear=SimpleNamespace(x=3, y=4, z=0))))
        data.odom("uav", msg, ros=True)
        sensor = SimpleNamespace(header=SimpleNamespace(stamp=SimpleNamespace(sec=1, nsec=200_000_000)),
                                 vertical_reference=2.2, vertical_position=0.3)
        data.sensor("uav", sensor)
        sample = data.take()["vehicles"][0]
        self.assertEqual(2.5, sample["value"])
        self.assertEqual(5.0, sample["speed_mps"])


class PartialObservationTests(unittest.TestCase):
    ids = ("uav", "ugv", "usv")

    def add(self, data, tick, skip=None, lost=None):
        for key in self.ids:
            if key != skip or lost == "sensor":
                data.add(tick, (key, "odom"), (tick / 1e9, 2., 3., .1))
            if key != skip or lost == "odom":
                data.add(tick, (key, "sensor"), (tick / 1e9,))

    @staticmethod
    def rows(data):
        return {v["id"]: v for v in data.take()["vehicles"]}

    def test_initially_missing_then_stale_for_each_model_and_each_channel(self):
        for target in self.ids:
            for channel in (None, "sensor", "odom"):
                with self.subTest(target=target, channel=channel):
                    data = Measurements(read_catalog())
                    self.add(data, 100_000_000, target, channel)
                    self.assertIsNone(data.take())  # grace for in-flight callbacks
                    self.add(data, 200_000_000, target, channel)
                    missing = self.rows(data)
                    self.assertEqual("missing", missing[target]["status"])
                    self.assertIsNone(missing[target]["observed_at_s"])
                    self.add(data, 300_000_000)
                    self.assertEqual("valid", self.rows(data)[target]["status"])
                    self.add(data, 400_000_000, target, channel)
                    self.add(data, 500_000_000, target, channel)
                    stale = self.rows(data)
                    self.assertEqual(("stale", 0.3), (stale[target]["status"], stale[target]["observed_at_s"]))
                    for key in ("x_m", "y_m", "z_m", "speed_mps", "value"):
                        self.assertIsNone(missing[target][key])
                        self.assertIsNone(stale[target][key])
                    for key in set(self.ids) - {target}:
                        self.assertEqual("valid", stale[key]["status"])
                        self.assertEqual((0.4, 0.4), (stale[key]["x_m"], stale[key]["value"]))
                    # Late completion cannot revise a published gap.
                    self.add(data, 400_000_000)
                    self.assertIsNone(data.take())
                    self.add(data, 600_000_000)
                    restored = self.rows(data)[target]
                    self.assertEqual(("valid", 0.6), (restored["status"], restored["observed_at_s"]))

    def test_mismatched_sensor_by_one_ns_cannot_fill_the_pair(self):
        data = Measurements(read_catalog())
        self.add(data, 100_000_000)
        data.take()
        self.add(data, 200_000_000, "usv", "sensor")
        data.add(200_000_001, ("usv", "sensor"), (1.,))
        self.add(data, 300_000_000, "usv")
        self.assertEqual("stale", self.rows(data)["usv"]["status"])

    def test_silence_emits_one_gap_and_discards_expired_backlog(self):
        data = Measurements(read_catalog())
        self.add(data, 0)
        data.take()
        self.add(data, 100_000_000)
        stats = SimpleNamespace(sim_time=SimpleNamespace(sec=1, nsec=0), paused=True)
        data.update_stats(stats)
        self.assertIsNone(data.take())
        stats.paused = False
        data.update_stats(stats)
        rows = self.rows(data)
        self.assertTrue(all(v["status"] == "stale" and v["observed_at_s"] == 0 for v in rows.values()))
        stats.sim_time.sec = 2
        data.update_stats(stats)
        self.assertIsNone(data.take())
        self.add(data, 2_000_000_000)
        self.assertTrue(all(row["status"] == "valid" for row in self.rows(data).values()))

    def test_partial_frames_sustain_lesson_but_all_channel_loss_times_out(self):
        for target in (*self.ids, None):
            with self.subTest(target=target):
                data = Measurements(read_catalog())
                events = []
                clock = SimpleNamespace(tick=-1)
                clock.monotonic = lambda: 10 + clock.tick / 10

                def step():
                    clock.tick += 1
                    sec, nsec = divmod(clock.tick * 100_000_000, 1_000_000_000)
                    data.update_stats(SimpleNamespace(sim_time=SimpleNamespace(sec=sec, nsec=nsec), paused=False))
                    if not clock.tick or target:
                        self.add(data, clock.tick * 100_000_000, target if clock.tick else None)
                    return "stop" if clock.tick > 70 else None

                journal = SimpleNamespace(path="test", send=lambda kind, **kwargs: events.append((kind, kwargs)))
                args = (journal, SimpleNamespace(read=step), SimpleNamespace(closed=lambda ready: False),
                        None, data, None, False)
                with patch.object(fleet_lesson, "time", clock), patch("fleet_stream.time", clock):
                    if target:
                        self.assertEqual("stop", fleet_lesson.watch(*args))
                        frames = [body for kind, body in events if kind == "frame"]
                        self.assertGreater(frames[-1]["sim_time_s"], 6)
                        self.assertEqual(2, sum(r["status"] == "valid" for r in frames[-1]["vehicles"]))
                    else:
                        with self.assertRaisesRegex(RuntimeError, "Нет синхронных показаний"):
                            fleet_lesson.watch(*args)
                        self.assertEqual(51, clock.tick)  # strict deadline, 100 ms polling
                        self.assertEqual(["ready", "frame", "frame"], [kind for kind, _ in events])
