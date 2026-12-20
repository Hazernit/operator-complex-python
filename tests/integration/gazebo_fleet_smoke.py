"""Opt-in real Harmonic / Jazzy checks on Linux. Only this test's child processes are touched."""

from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
from queue import Queue
import signal
import subprocess
import threading
import time

import pytest


SCRIPT = Path(__file__).resolve().parents[2] / "simulation" / "gazebo" / "fleet_lesson.py"


class Lesson:
    def __init__(self, process):
        self.process = process
        self.queue = Queue()
        self.events = []
        self.reader = threading.Thread(target=self.read, daemon=True)
        self.reader.start()

    def read(self):
        for line in self.process.stdout:
            self.queue.put(line)
        self.queue.put(None)

    def send(self, command):
        self.process.stdin.write((command + "\n").encode())
        self.process.stdin.flush()

    def receive(self, event_type, timeout=12):
        deadline = time.monotonic() + timeout
        while True:
            line = self.queue.get(timeout=max(0.01, deadline - time.monotonic()))
            assert line is not None, f"Unexpected EOF waiting for {event_type}"
            record = json.loads(line)
            self.events.append(record)
            assert record["type"] == event_type or record["type"] == "frame", record
            if record["type"] == event_type:
                return record
            assert time.monotonic() < deadline, event_type

    def verify_shutdown(self, reason):
        stopped = self.receive("stopped")
        assert stopped["reason"] == reason
        assert self.process.wait(timeout=6) == int(reason == "error")
        self.reader.join(timeout=1)
        assert not self.reader.is_alive()
        with pytest.raises(ProcessLookupError):
            os.killpg(self.process.pid, 0)
        log = Path(stopped["result_path"])
        assert log.stat().st_mode & 0o077 == 0
        assert [json.loads(e) for e in log.read_text(encoding="utf-8").splitlines()] == self.events
        assert all(e["session_id"] == stopped["session_id"] for e in self.events)
        frames = [e for e in self.events if e["type"] == "frame"]
        assert stopped["frames"] == len(frames)
        assert stopped["partial_frames"] == sum(
            any(row["status"] != "valid" for row in event["vehicles"]) for event in frames
        )
        assert [e["sequence"] for e in frames] == list(range(1, len(frames) + 1))
        assert all(a["sim_time_s"] < b["sim_time_s"] for a, b in zip(frames, frames[1:]))
        print("Closed", stopped["session_id"], reason, len(frames), "frames, journal matches, group gone")


@contextmanager
def lesson(output, *flags, script=SCRIPT):
    proc = subprocess.Popen(
        ["/usr/bin/python3", "-u", str(script), "--headless", "--managed-group",
         "--output-dir", str(output), *flags],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, start_new_session=True,
    )
    try:
        session = Lesson(proc)
        session.receive("starting")
        session.receive("ready", timeout=40)
        yield session
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=7)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        proc.stdin.close()
        proc.stdout.close()


def test_direct_ros_bridge_failure_and_restart(tmp_path):
    ids = set()
    for iteration, channel in enumerate(("gazebo", "ros2", "ros2")):
        with lesson(tmp_path, "--transport", channel) as session:
            first = session.receive("frame")
            assert first["session_id"] not in ids
            ids.add(first["session_id"])
            assert [v["id"] for v in first["vehicles"]] == ["uav", "ugv", "usv"]
            assert [v["sensor"] for v in first["vehicles"]] == ["altimeter", "imu", "magnetometer"]
            for _ in range(4):
                later = session.receive("frame")
            for before, after in zip(first["vehicles"], later["vehicles"]):
                assert math.dist((before["x_m"], before["y_m"]), (after["x_m"], after["y_m"])) > 0.05
                assert 0.1 < after["speed_mps"] < 1
                assert math.isfinite(after["value"])
                print(channel, after)
            air, ground, water = later["vehicles"]
            assert abs(air["value"] - air["z_m"]) < 0.01
            assert 18.9 < ground["value"] < 19.2
            assert abs(water["value"]) < 100
            if iteration == 0:
                session.send("pause")
                session.receive("paused")
                time.sleep(5.3)  # longer than the ordinary measurement-loss timeout
                assert session.queue.empty()
                session.send("resume")
                session.receive("resumed")
                session.receive("frame")
                session.send("stop")
                session.verify_shutdown("stop")
            elif iteration == 1:
                group = session.process.pid
                children = Path(f"/proc/{group}/task/{group}/children").read_text().split()
                bridge, = (int(pid) for pid in children
                           if Path(f"/proc/{pid}/exe").readlink().name == "parameter_bridge")
                handle = os.pidfd_open(bridge)
                try:
                    assert os.getpgid(bridge) == group
                    topic = f"/operator/lesson_{first['session_id']}/uav/odometry"
                    assert topic.encode() in Path(f"/proc/{bridge}/cmdline").read_bytes()
                    signal.pidfd_send_signal(handle, signal.SIGTERM)
                finally:
                    os.close(handle)
                assert "ros_gz_bridge" in session.receive("error")["message"]
                session.verify_shutdown("error")
            else:
                session.process.terminate()
                session.verify_shutdown("signal")


def test_custom_manifest_and_disconnected_parent(tmp_path):
    manifest = tmp_path / "Пример полигона.json"
    manifest.write_text(json.dumps({"schema_version": 1, "models": [
        {"id": "ugv", "name": "Почта 7", "color": "#779911", "scale": 0.9,
         "parts": [{"shape": "box", "color": "#882255", "xyz": [-0.2, 0, 0.32],
                    "size": [0.2, 0.2, 0.12]}]},
    ]}), encoding="utf-8")
    with lesson(tmp_path, "--manifest", str(manifest)) as session:
        vehicle, = session.receive("frame")["vehicles"]
        assert (vehicle["id"], vehicle["name"]) == ("ugv", "Почта 7")
        session.process.stdin.close()
        session.verify_shutdown("eof")


@pytest.mark.parametrize("transport", ["gazebo", "ros2"])
def test_real_sensor_disconnect_and_restore_in_one_session(tmp_path, transport):
    driver = Path(__file__).with_name("gazebo_fleet_disconnect.py")
    with lesson(tmp_path, "--transport", transport, script=driver) as session:
        assert session.events[0]["observation_policy"] == "partial-v1"
        observed = {}
        phases = []
        stamps = []
        healthy_tracks = {"ugv": [], "usv": []}
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            frame = session.receive("frame")
            gaps = []
            for v in frame["vehicles"]:
                key = v["id"]
                numbers = [v[k] for k in ("x_m", "y_m", "z_m", "speed_mps", "value")]
                if v["status"] == "valid":
                    assert all(map(math.isfinite, numbers))
                    assert v["observed_at_s"] == frame["sim_time_s"]
                    observed[key] = v["observed_at_s"]
                else:
                    gaps.append((key, v["status"]))
                    assert all(n is None for n in numbers)
                    assert v["observed_at_s"] == observed.get(key)
            assert len(gaps) <= 1
            if gaps == [("uav", "stale")]:
                stamps.append(time.monotonic())
                for v in frame["vehicles"]:
                    if v["id"] in healthy_tracks:
                        healthy_tracks[v["id"]].append((v["x_m"], v["y_m"]))
            phase = gaps[0] if gaps else "complete"
            if not phases or phase != phases[-1]:
                phases.append(phase)
                print(transport, frame["sequence"], frame["sim_time_s"], phase)
            if phases[-2:] == [("usv", "stale"), "complete"]:
                break
        assert phases == [("uav", "missing"), "complete", ("uav", "stale"), "complete",
                          ("ugv", "stale"), "complete", ("usv", "stale"), "complete"]
        assert stamps[-1] - stamps[0] > 5.0
        for key, track in healthy_tracks.items():
            assert len(track) >= 10 and math.dist(track[0], track[-1]) > .1
            print(transport, key, len(track), "fresh points during the long interruption")
        session.send("stop")
        session.verify_shutdown("stop")
