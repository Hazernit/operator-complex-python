import json
import unittest
from dataclasses import replace
from pathlib import Path

from compare_traces import angle_error_deg, compare, fixtures, report


class ComparisonExamples(unittest.TestCase):
    def setUp(self):
        self.cases = fixtures()
        self.base = self.cases["clean"]
        self.rows = self.base.samples

    def test_examples(self):
        results = {key: compare(trace)["outcome"] for key, trace in self.cases.items()}
        self.assertEqual(results, {
            "clean": "within_demo_limits", "small_bias": "within_demo_limits",
            "swapped_axes": "mismatch", "missing_middle": "insufficient",
            "wrong_clock": "insufficient", "other_attempt": "invalid_context",
            "replay": "invalid_context",
        })

    def test_circular_angles_and_distance(self):
        self.assertEqual(angle_error_deg(359, 1), 2)
        self.assertEqual(angle_error_deg(1, 359), 2)
        self.assertEqual(angle_error_deg(0, 180), 180)
        result = compare(self.cases["small_bias"])
        self.assertEqual(result["course_max_deg"], 2)
        self.assertEqual(result["distance_rmse_m"], 0.05)

    def test_missing_is_not_zero(self):
        gap = compare(self.cases["missing_middle"])
        self.assertEqual((gap["matched"], gap["longest_gap_samples"]), (16, 5))
        self.assertEqual(gap["distance_rmse_m"], 0)
        self.assertFalse(gap["sufficient_coverage"])
        shifted = compare(self.cases["wrong_clock"])
        self.assertIsNone(shifted["distance_rmse_m"])
        self.assertEqual(shifted["unmatched_observed"], 21)

    def test_time_boundaries(self):
        for offset, expected in ((-10, 21), (10, 21), (-11, 20), (11, 20)):
            row = replace(self.rows[0], t_ms=40+offset)
            result = compare(replace(self.base, samples=(row,) + self.rows[1:]))
            self.assertEqual(result["matched"], expected)

    def test_duplicate_and_reset(self):
        first = self.rows[0]
        self.assertEqual(compare(replace(self.base, samples=(first,) + self.rows))["outcome"],
                         "non_increasing_clock")
        self.assertEqual(compare(replace(self.base, samples=self.rows[::-1]))["outcome"],
                         "non_increasing_clock")
        second = replace(first, t_ms=first.t_ms+1)
        result = compare(replace(self.base, samples=(first, second)))
        self.assertEqual(result["outcome"], "ambiguous_match")

    def test_unobservable_and_invalid_values(self):
        self.assertEqual(compare(replace(self.base, samples=()))["outcome"], "insufficient")
        for value in (None, float("nan"), -1, 360, True):
            invalid = replace(self.rows[0], course_deg=value)
            result = compare(replace(self.base, samples=(invalid,)))
            self.assertEqual(result["outcome"], "invalid_sample")

    def test_known_mismatch_is_preserved_when_data_are_missing(self):
        bad = replace(self.rows[0], course_deg=180)
        result = compare(replace(self.base, samples=(bad,)))
        self.assertEqual(result["outcome"], "mismatch")
        self.assertEqual(result["violations"], ["course"])
        self.assertFalse(result["sufficient_coverage"])

    def test_report_matches_snapshot(self):
        snapshot = Path(__file__).with_name("example.json").read_text(encoding="utf-8")
        self.assertEqual(json.loads(snapshot), json.loads(json.dumps(report())))


if __name__ == "__main__":
    unittest.main()
