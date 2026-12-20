"""Checks on the offline research fixture only."""
import json
from math import pi
from pathlib import Path
import unittest

from review import RECORDING, analyse, inside, DEMO_RECT

HERE = Path(__file__).resolve().parent


class ReviewExample(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = RECORDING.read_bytes()
        cls.data = analyse(cls.raw)

    def test_exact_result(self):
        self.assertEqual(self.data, json.loads((HERE / "result.json").read_text()))

    def test_reject_modified_recording(self):
        with self.assertRaises(ValueError):
            analyse(self.raw[:-1])

    def test_arc(self):
        self.assertEqual(self.data["rows"]["pose"], 33)
        self.assertTrue(0 < 9 * pi - self.data["length_m"] < 0.003)

    def test_world_mismatch(self):
        self.assertEqual(self.data["sample_times_in_recording_rectangle_s"], [])
        self.assertEqual(self.data["negative_control_wrong_demo_rectangle_s"],
                         [0.75 * i for i in range(10, 18)])

    def test_gap(self):
        gap = self.data["missing_pose_at_12s"]
        self.assertEqual(gap["valid_edges"], 30)
        self.assertEqual(gap["coverage"], 30 / 32)
        self.assertLess(gap["valid_length_m"], self.data["length_m"] - 1.76)

    def test_same_prediction_targets(self):
        self.assertEqual(self.data["one_step"]["pairs"], self.data["rows"]["pose"] - 2)
        self.assertLess(self.data["one_step"]["linear_max_error_m"], 0.044)

    def test_radius_counterexample(self):
        self.assertFalse(inside((31.5, 20), DEMO_RECT))
        self.assertTrue(inside((31.5, 20), DEMO_RECT, margin=1))
        case = self.data["predicate_example"]
        self.assertTrue(case["first_inside_obstacle"] and case["intermediate_test"])
        self.assertTrue(case["centre_clear_with_1m_margin"] and case["final_test_at_rest"])

    def test_example_integrity_only(self):
        example = json.loads((HERE / "decision-example.json").read_text())
        self.assertEqual(example["origin"], "synthetic")
        self.assertEqual(example["prepared_variant"], example["events"][2]["draft"])
        self.assertEqual(example["source_event"], example["events"][0]["evidence"])
        self.assertEqual({e["t_sim_s"] for e in example["events"]}, {10})
        self.assertEqual([e["n"] for e in example["events"]], list(range(1, 7)))
        self.assertEqual(example["assignment"]["ordered_targets"], ["A", "B", "C"])
        self.assertEqual(example["events"][2]["ordered_targets"], ["A", "B2", "C"])
        self.assertFalse(example["expected"]["visit_confirmed"])
