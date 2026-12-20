"""Contract checks without installing Gazebo, ROS 2 or a GUI in the backend job."""

import asyncio
import math
import os
from types import SimpleNamespace

import pytest

from backend.simulation.pendulum import TOPIC, odometry
from backend.simulation.pendulum_ros import (
    bridge_arguments, configure_local_ros, receive_odometry, watch_bridge,
)


def test_lesson_uses_only_a_private_one_way_ros_topic(monkeypatch):
    # The real provider owns a dedicated child environment.
    monkeypatch.setattr(os, "environ", {
        "ROS_DISTRO": "jazzy", "ROS_STATIC_PEERS": "unset-me", "ROS_DISCOVERY_SERVER": "unset-me",
        "ROS_AUTOMATIC_DISCOVERY_RANGE": "SUBNET", "ROS_DOMAIN_ID": "0", "ROS_LOCALHOST_ONLY": "0",
    })
    first = configure_local_ros("1" * 32)
    second = configure_local_ros("2" * 32)
    assert first != second
    assert os.environ["ROS_AUTOMATIC_DISCOVERY_RANGE"] == "LOCALHOST"
    assert 1 <= int(os.environ["ROS_DOMAIN_ID"]) <= 100
    assert {"ROS_STATIC_PEERS", "ROS_DISCOVERY_SERVER", "ROS_LOCALHOST_ONLY"}.isdisjoint(os.environ)
    assert bridge_arguments(TOPIC, first) == (
        "/model/lesson_pendulum/odometry@nav_msgs/msg/Odometry[gz.msgs.Odometry",
        "--ros-args", "-r", f"/model/lesson_pendulum/odometry:={first}",
    )


@pytest.mark.parametrize(("transport", "reason"), [("ros2", "Jazzy"), ("unknown", "gazebo или ros2")])
def test_unavailable_transport_never_falls_back_to_other_data(monkeypatch, transport, reason):
    monkeypatch.setenv("OPERATOR_PENDULUM_TRANSPORT", transport)
    monkeypatch.delenv("ROS_DISTRO", raising=False)

    async def open_session():
        async with odometry("1" * 32, lambda point: None):
            pytest.fail("Неожиданный запуск другого источника")

    with pytest.raises(RuntimeError, match=reason):
        asyncio.run(open_session())


def test_bad_delayed_and_duplicate_ros_samples_do_not_refresh_receipt_time():
    observations = []
    receive = receive_odometry(observations.append)

    def send(sec, nsec, x, y=0.0):
        receive(SimpleNamespace(
            header=SimpleNamespace(stamp=SimpleNamespace(sec=sec, nanosec=nsec)),
            pose=SimpleNamespace(pose=SimpleNamespace(position=SimpleNamespace(x=x, y=y))),
        ))

    send(-1, 0, 0.1)
    send(1, 1_000_000_000, 0.1)
    send(1, 1, 0.25)
    send(1, 1, 0.33)
    send(1, 0, 0.4)
    send(2, 0, math.nan)
    send(2, 1, 0.4, math.inf)
    send(1, 2, -0.5)
    assert [point.x for point in observations] == [0.25, -0.5]


def test_bridge_exit_is_reported_instead_of_waiting_for_stale_data():
    with pytest.raises(RuntimeError, match=r"ros_gz_bridge.+17"):
        asyncio.run(watch_bridge(SimpleNamespace(returncode=17), None))
