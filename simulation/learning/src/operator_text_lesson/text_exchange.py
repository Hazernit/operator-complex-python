"""One recorded sequence, two ROS 2 nodes, no simulator or command topics."""

from contextlib import ExitStack
from time import monotonic
from uuid import uuid4

import rclpy
from rclpy.executors import SingleThreadedExecutor
from std_msgs.msg import String


def test_text_exchange(monkeypatch):
    # Limit discovery to this process even when the shell was set up for another ROS project.
    monkeypatch.setenv("ROS_AUTOMATIC_DISCOVERY_RANGE", "OFF")
    monkeypatch.setenv("RMW_IMPLEMENTATION", "rmw_fastrtps_cpp")
    monkeypatch.setenv("SKIP_DEFAULT_XML", "1")
    for key in ("ROS_STATIC_PEERS", "ROS_DISCOVERY_SERVER", "ROS_LOCALHOST_ONLY",
                "FASTRTPS_DEFAULT_PROFILES_FILE", "FASTDDS_DEFAULT_PROFILES_FILE"):
        monkeypatch.delenv(key, raising=False)

    topic = f"/operator/lesson_{uuid4().hex}/text"
    expected = ["01 Начало", "02 Измерение", "03 Конец"]
    received = []
    with ExitStack() as cleanup:
        rclpy.init(args=[], domain_id=67)
        cleanup.callback(rclpy.try_shutdown)
        for_node = dict(enable_rosout=False, start_parameter_services=False)
        sender = rclpy.create_node("lesson_sender", **for_node)
        cleanup.callback(sender.destroy_node)
        reader = rclpy.create_node("lesson_reader", **for_node)
        cleanup.callback(reader.destroy_node)
        executor = SingleThreadedExecutor()
        cleanup.callback(executor.shutdown)
        executor.add_node(sender)
        executor.add_node(reader)
        publisher = sender.create_publisher(String, topic, 3)
        reader.create_subscription(String, topic, lambda msg: received.append(msg.data), 3)

        deadline = monotonic() + 8
        while publisher.get_subscription_count() == 0 and monotonic() < deadline:
            executor.spin_once(timeout_sec=0.1)
        assert publisher.get_subscription_count() == 1, "Локальный подписчик не найден"
        for text in expected:
            publisher.publish(String(data=text))
        while len(received) < len(expected) and monotonic() < deadline:
            executor.spin_once(timeout_sec=0.1)
        print(f"Получено {len(received)} из {len(expected)}: {received}")
        assert received == expected
