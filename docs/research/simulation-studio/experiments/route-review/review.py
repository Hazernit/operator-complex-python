"""Arithmetic checks on fixed public fixtures. No imports from the application."""
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from math import dist, fsum
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[5]
RECORDING = ROOT / "examples" / "mixed-route.txt"
EXPECTED = "1fb00a4cc5095ac133c41c2c0898c4aa331bd842d25a35626eb4ff0b179d238d"
DEMO_RECT = (32, 16, 39, 24)  # world.py:11 at 2e34eb0, first rectangle only
TXT_RECT = (58, 24, 68, 40)  # mixed-route.txt:3, point samples only


def inside(p, rect, margin=0):
    x, y = p
    x0, y0, x1, y1 = rect
    return x0 - margin <= x <= x1 + margin and y0 - margin <= y <= y1 + margin


def analyse(raw):
    if sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("Input differs from the pinned recording (including line endings)")
    lines = (s for s in io.StringIO(raw.decode("utf-8")) if not s.startswith("#"))
    rows = list(csv.DictReader(lines))
    samples = [(float(r["time_s"]), (float(r["x_m"]), float(r["y_m"])))
               for r in rows if r["type"] == "pose"]
    step = 0.75
    if len(samples) != 33 or any(t != i * step for i, (t, _) in enumerate(samples)):
        raise ValueError("Unexpected time grid")
    poses = [p for _, p in samples]
    legs = [dist(a, b) for a, b in zip(poses, poses[1:])]
    # Remove only the middle pose in memory, retaining the original time grid.
    reduced = [(t, p) for t, p in samples if t != 12]
    adjacent = [(b[0] - a[0], dist(a[1], b[1])) for a, b in zip(reduced, reduced[1:])]
    valid = [length for dt, length in adjacent if dt == step]
    # One-step retrospective baselines. Both use identical targets, t = 1.50...24.
    # Neither uses the target (or any later sample) when constructing the estimate.
    errors = []
    for a, b, observed in zip(poses, poses[1:], poses[2:]):
        linear = tuple(2 * y - x for x, y in zip(a, b))
        errors.append((dist(b, observed), dist(linear, observed)))
    # Hand substitution into service.py:389-390. No mission is started.
    centre, first, last = (30, 20), (32.1, 20), (30, 20)
    return {
        "source_sha256": EXPECTED,
        "rows": dict(Counter(r["type"] for r in rows)),
        "duration_s": samples[-1][0] - samples[0][0],
        "length_m": round(fsum(legs), 6),
        "sample_times_in_recording_rectangle_s": [t for t, p in samples if inside(p, TXT_RECT)],
        "negative_control_wrong_demo_rectangle_s": [t for t, p in samples if inside(p, DEMO_RECT)],
        "missing_pose_at_12s": {
            "valid_edges": len(valid), "reference_edges": len(legs),
            "coverage": len(valid) / len(legs),
            "valid_length_m": round(fsum(valid), 6),
            "invalid_bridge_length_m": round(fsum(d for dt, d in adjacent if dt != step), 6),
        },
        "one_step": {
            "horizon_s": step, "pairs": len(errors),
            "hold_mean_error_m": round(mean(e[0] for e in errors), 6),
            "linear_mean_error_m": round(mean(e[1] for e in errors), 6),
            "linear_max_error_m": round(max(e[1] for e in errors), 6),
        },
        "predicate_example": {
            "centre_clear_with_1m_margin": not inside(centre, DEMO_RECT, 1),
            "first_inside_obstacle": inside(first, DEMO_RECT),
            "first_distance_m": round(dist(centre, first), 6),
            "intermediate_test": dist(centre, first) <= 2.5,
            "final_test_at_rest": dist(centre, last) <= 0.8 and 0.0 <= 0.85,
        },
    }


if __name__ == "__main__":
    print(json.dumps(analyse(RECORDING.read_bytes()), indent=2, sort_keys=True))
