"""Write and inspect a synthetic classroom conveyor log, without ROS nodes."""

import json
import math
from pathlib import Path
import sys

from rclpy.serialization import deserialize_message, serialize_message
from rosbag2_py import ConverterOptions, SequentialReader, SequentialWriter
from rosbag2_py import StorageOptions, TopicMetadata
from std_msgs.msg import Float64


REFERENCE = "/classroom/reference_speed"
OBSERVED = "/classroom/observed_speed"
PERIOD_NS = 100_000_000
EPOCH_NS = 1_000_000_000
SAMPLE_COUNT = 600


def write_fixture(path):
    writer = SequentialWriter()
    writer.open(StorageOptions(uri=str(path), storage_id="mcap"), ConverterOptions("cdr", "cdr"))
    try:
        for topic in (REFERENCE, OBSERVED):
            writer.create_topic(TopicMetadata(
                id=0, name=topic, type="std_msgs/msg/Float64", serialization_format="cdr"
            ))
        for index in range(SAMPLE_COUNT):
            timestamp = EPOCH_NS + index * PERIOD_NS
            reference = float(100 <= index < 400) * 0.4
            observed = float(103 <= index < 403) * 0.4
            writer.write(REFERENCE, serialize_message(Float64(data=reference)), timestamp)
            if not 220 <= index < 225:
                writer.write(OBSERVED, serialize_message(Float64(data=observed)), timestamp)
    finally:
        writer.close()


def inspect_fixture(path):
    reader = SequentialReader()
    reader.open(StorageOptions(uri=str(path), storage_id="mcap"), ConverterOptions("cdr", "cdr"))
    indexed = {REFERENCE: {}, OBSERVED: {}}
    while reader.has_next():
        topic, data, timestamp = reader.read_next()
        values = indexed[topic]
        if values and timestamp <= next(reversed(values)):
            raise ValueError(f"Timestamps out of order or duplicated on {topic}")
        values[timestamp] = deserialize_message(data, Float64).data

    reference = indexed[REFERENCE]
    observed = indexed[OBSERVED]
    common = sorted(reference.keys() & observed.keys())
    observed_times = list(observed)
    errors = [abs(reference[time] - observed[time]) for time in common]
    first_reference_zero = next(time for time in reference if time > EPOCH_NS + 30_000_000_000
                                and reference[time] == 0)
    first_observed_zero = next(time for time in observed if time >= first_reference_zero
                               and observed[time] == 0)
    return {
        "observed_and_reference_pairs": len(common),
        "observed_missing": len(reference.keys() - observed.keys()),
        "observed_gap_max_ms": max(right - left for left, right in
                                   zip(observed_times, observed_times[1:])) // 1_000_000,
        "paired_mae_m_per_s": round(math.fsum(errors) / len(errors), 9),
        "reference_samples": len(reference),
        "observations": len(observed),
        "reference_zero_to_observed_zero_ms": (first_observed_zero - first_reference_zero) // 1_000_000,
    }


if __name__ == "__main__":
    fixture_path = Path(sys.argv[1])
    write_fixture(fixture_path)
    results = inspect_fixture(fixture_path)
    expected = {
        "observed_and_reference_pairs": 595,
        "observed_missing": 5,
        "observed_gap_max_ms": 600,
        "paired_mae_m_per_s": 0.004033613,
        "reference_samples": 600,
        "observations": 595,
        "reference_zero_to_observed_zero_ms": 300,
    }
    if results != expected:
        raise AssertionError(f"Expected {expected}, observed {results}")
    print(json.dumps(results, indent=2, sort_keys=True))
