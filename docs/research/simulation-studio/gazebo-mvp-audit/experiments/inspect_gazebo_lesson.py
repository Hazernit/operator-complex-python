"""Verify three recorded runs of the standalone Gazebo physics lesson."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys

from gz.msgs10.clock_pb2 import Clock
from gz.msgs10.imu_pb2 import IMU


def ns(time):
    return time.sec * 1_000_000_000 + time.nsec


def messages(log, topic):
    with closing(sqlite3.connect(f"{log.resolve().as_uri()}?mode=ro", uri=True)) as connection:
        return [row[0] for row in connection.execute("""
            SELECT messages.message
            FROM messages JOIN topics ON messages.topic_id = topics.id
            WHERE topics.name = ? ORDER BY messages.id
        """, (topic,))]


def inspect(log):
    imu_payloads = messages(log, "/lab/imu")
    observations = [IMU.FromString(payload) for payload in imu_payloads]
    clocks = [Clock.FromString(payload) for payload in messages(log, "/clock")]
    sim_times = [ns(clock.sim) for clock in clocks]
    imu_times = [ns(observation.header.stamp) for observation in observations]
    expected_clock = list(range(1_000_000, 5_000_000_001, 1_000_000))
    expected_imu = [1_000_000, *range(100_000_000, 5_000_000_001, 100_000_000)]
    if sim_times != expected_clock or imu_times != expected_imu:
        raise AssertionError(f"Unexpected sim clock or IMU timestamps in {log}")
    if abs(observations[-1].linear_acceleration.z - 9.81) > 0.01:
        raise AssertionError(f"Resting IMU sample outside tolerance in {log}")
    sim_duration = sim_times[-1] - sim_times[0]
    real_duration = ns(clocks[-1].real) - ns(clocks[0].real)
    return {
        "clock_samples": len(clocks),
        "imu_samples": len(observations),
        "log_bytes": log.stat().st_size,
        "real_time_factor": round(sim_duration / real_duration, 4),
        "resting_acceleration_z_m_s2": round(observations[-1].linear_acceleration.z, 7),
        "sim_last_ns": sim_times[-1],
    }, imu_payloads


if __name__ == "__main__":
    results = [inspect(Path(argument)) for argument in sys.argv[1:]]
    if len(results) != 3 or not all(payloads == results[0][1] for _, payloads in results):
        raise AssertionError("Expected identical IMU message payloads on three local runs")
    print(json.dumps({
        "imu_payloads_identical": True,
        "runs": [result for result, _ in results],
    }, indent=2, sort_keys=True))
