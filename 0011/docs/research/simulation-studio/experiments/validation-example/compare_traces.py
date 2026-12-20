"""Small synthetic counterexamples for reviewing a trace comparison protocol."""

from dataclasses import asdict, dataclass, replace
import json
from math import hypot, isfinite, sqrt
from statistics import median


@dataclass(frozen=True)
class Sample:
    t_ms: int
    x_m: float
    y_m: float
    course_deg: float


@dataclass(frozen=True)
class Trace:
    samples: tuple[Sample, ...]
    attempt: str = "fixture-A"
    object_id: str = "point-A"
    origin: str = "synthetic"
    frame: str = "local-xy-m"
    clock_offset_ms: int = 40


# Toy thresholds for this 10 Hz grid only. They are not platform requirements.
STEP_MS = 100
WINDOW_MS = 10
LIMITS = {"min_coverage": 0.95, "max_consecutive_misses": 1,
          "max_distance_m": 0.06, "max_course_error_deg": 3.0}
REFERENCE = tuple(Sample(STEP_MS * i, 0.1 * i, 1 + 0.025 * i, (359 + 2 * i) % 360)
                  for i in range(21))


def angle_error_deg(a, b):
    return abs((a - b + 180) % 360 - 180)


def compare(trace):
    """Match to a known uniform grid with disjoint windows and no interpolation."""
    if (trace.attempt, trace.object_id, trace.origin, trace.frame) != (
            "fixture-A", "point-A", "synthetic", "local-xy-m"):
        return {"outcome": "invalid_context"}
    if type(trace.clock_offset_ms) is not int:
        return {"outcome": "invalid_clock"}
    matched = {}
    last = None
    for sample in trace.samples:
        if type(sample.t_ms) is not int or any(
                type(value) not in (int, float) or not isfinite(value)
                for value in (sample.x_m, sample.y_m, sample.course_deg)
        ) or not 0 <= sample.course_deg < 360:
            return {"outcome": "invalid_sample"}
        if last is not None and sample.t_ms <= last:
            return {"outcome": "non_increasing_clock"}
        last = sample.t_ms
        corrected = sample.t_ms - trace.clock_offset_ms
        index = (corrected + STEP_MS // 2) // STEP_MS
        if not 0 <= index < len(REFERENCE):
            continue
        if abs(corrected - REFERENCE[index].t_ms) > WINDOW_MS:
            continue
        if index in matched:
            return {"outcome": "ambiguous_match"}
        matched[index] = sample

    distances, angles, missing = [], [], []
    gap = longest_gap = 0
    for i, ref in enumerate(REFERENCE):
        if i not in matched:
            gap += 1
            longest_gap = max(longest_gap, gap)
            missing.append(ref.t_ms)
            continue
        gap = 0
        observed = matched[i]
        distances.append(hypot(observed.x_m - ref.x_m, observed.y_m - ref.y_m))
        angles.append(angle_error_deg(observed.course_deg, ref.course_deg))

    coverage = len(matched) / len(REFERENCE)
    enough = (coverage >= LIMITS["min_coverage"] and
              longest_gap <= LIMITS["max_consecutive_misses"])
    violations = []
    if distances and max(distances) > LIMITS["max_distance_m"]:
        violations.append("distance")
    if angles and max(angles) > LIMITS["max_course_error_deg"]:
        violations.append("course")
    outcome = "mismatch" if violations else ("within_demo_limits" if enough else "insufficient")
    return {
        "outcome": outcome, "violations": violations, "sufficient_coverage": enough,
        "expected": len(REFERENCE), "observed": len(trace.samples), "matched": len(matched),
        "unmatched_observed": len(trace.samples) - len(matched),
        "coverage": round(coverage, 6), "longest_gap_samples": longest_gap,
        "missing_reference_ms": missing,
        "distance_rmse_m": round(sqrt(sum(d*d for d in distances) / len(distances)), 6)
        if distances else None,
        "distance_median_m": round(median(distances), 6) if distances else None,
        "distance_max_m": round(max(distances), 6) if distances else None,
        "course_max_deg": round(max(angles), 6) if angles else None,
    }


def fixtures():
    aligned = Trace(tuple(replace(s, t_ms=s.t_ms + 40 + (i % 3 - 1) * 3)
                          for i, s in enumerate(REFERENCE)))
    return {
        "clean": aligned,
        "small_bias": replace(aligned, samples=tuple(
            replace(s, x_m=s.x_m+0.03, y_m=s.y_m+0.04, course_deg=(s.course_deg+2) % 360)
            for s in aligned.samples)),
        "swapped_axes": replace(aligned, samples=tuple(
            replace(s, x_m=s.y_m, y_m=s.x_m) for s in aligned.samples)),
        "missing_middle": replace(aligned, samples=aligned.samples[:8] + aligned.samples[13:]),
        "wrong_clock": replace(aligned, clock_offset_ms=0),
        "other_attempt": replace(aligned, attempt="fixture-B"),
        "replay": replace(aligned, origin="recording"),
    }


def report():
    return {
        "scope": "synthetic-only, uniform 10 Hz grid, illustrative tolerances",
        "limits": LIMITS, "window_ms": WINDOW_MS, "step_ms": STEP_MS,
        "reference": [asdict(x) for x in REFERENCE],
        "cases": {name: {"in": asdict(trace), "result": compare(trace)}
                  for name, trace in fixtures().items()},
    }


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, indent=2, allow_nan=False))
