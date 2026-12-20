"""Small synthetic test of review eligibility. No sensor, image recognition, HTTP or grades."""
import json

EXPECTED = {"run": "demo-1", "source": "synthetic", "world": "cards@1", "rule": "labels@1"}
REFERENCE = [(0, "amber"), (100, "blue"), (200, "green")]
GOOD = {"origin": EXPECTED, "complete": True, "labels": REFERENCE}


def compare(trace):
    # The reference belongs to one fixed lesson. Do not select by numerical seed alone.
    if trace["origin"] != EXPECTED:
        return "wrong_origin", None
    if not trace["complete"]:
        return "unfinished", None
    times = [t for t, _ in trace["labels"]]
    if times != [t for t, _ in REFERENCE]:
        return "invalid_timeline", None
    if any(value is None for _, value in trace["labels"]):
        return "missing_label", None
    differences = [t for (t, value), (_, expected) in zip(trace["labels"], REFERENCE)
                   if value != expected]
    return ("different" if differences else "equal"), differences


def test_cases():
    yield "baseline", GOOD, ("equal", [])
    yield "one_difference", dict(GOOD, labels=[REFERENCE[0], (100, "amber"), REFERENCE[2]]), (
        "different", [100])
    for key in EXPECTED:
        changed = dict(EXPECTED, **{key: "other"})
        yield f"other_{key}", dict(GOOD, origin=changed), ("wrong_origin", None)
    yield "early_finish", dict(GOOD, complete=False, labels=REFERENCE[:2]), ("unfinished", None)
    for name, labels in [
        ("time_gap", REFERENCE[::2]),
        ("duplicate", REFERENCE + [REFERENCE[-1]]),
        ("out_of_order", list(reversed(REFERENCE))),
    ]:
        yield name, dict(GOOD, labels=labels), ("invalid_timeline", None)
    yield "no_label", dict(GOOD, labels=[REFERENCE[0], (100, None), REFERENCE[2]]), (
        "missing_label", None)


def main():
    report = {}
    for case, record, expected in test_cases():
        actual = compare(record)
        if actual != expected:
            raise AssertionError((case, actual, expected))
        report[case] = {"status": actual[0], "different_at_ms": actual[1]}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
