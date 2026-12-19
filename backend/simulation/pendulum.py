"""Опубликовать одометрию учебного маятника Gazebo через локальный Dashboard v2."""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import shutil
import socket
import sys
from uuid import uuid4

import uvicorn

from ..main import create_app
from ..vehicles.memory import InMemoryVehicleRepositoryV2
from ..vehicles.models import Position, VehicleV2, VehiclesSnapshotV2


WORLD = Path(__file__).with_suffix(".sdf")
TOPIC = "/model/lesson_pendulum/odometry"


def report(**message):
    print(json.dumps(message, ensure_ascii=False), flush=True)


async def stop_process(process):
    if process.returncode is not None:
        return
    try:
        process.terminate()
        await asyncio.wait_for(process.wait(), timeout=2)
    except TimeoutError:
        process.kill()
        await process.wait()
    except ProcessLookupError:
        await process.wait()


@asynccontextmanager
async def odometry(session_id, publish):
    transport = os.environ.get("OPERATOR_PENDULUM_TRANSPORT", "gazebo")
    if transport == "ros2":
        from .pendulum_ros import ros_odometry

        async with ros_odometry(session_id, TOPIC, publish, stop_process) as watching:
            yield watching
        return
    if transport != "gazebo":
        raise RuntimeError("OPERATOR_PENDULUM_TRANSPORT должен быть gazebo или ros2.")
    try:
        from gz.msgs10.odometry_pb2 import Odometry
        from gz.transport13 import Node
    except ImportError as error:
        print(error, file=sys.stderr)
        raise RuntimeError("Недоступны модули Gazebo. Проверьте Transport 13, Msgs 10 и protobuf.") from error

    def receive(message):
        if message.pose.HasField("position"):
            publish(message.pose.position)

    node = Node()
    if not node.subscribe(Odometry, TOPIC, receive):
        raise RuntimeError("Не удалось подписаться на одометрию Gazebo.")
    try:
        yield None
    finally:
        node.unsubscribe(TOPIC)


async def run():
    if sys.platform != "linux":
        raise RuntimeError("Учебный провайдер Gazebo доступен на Linux.")
    gz = shutil.which("gz")
    if gz is None:
        raise RuntimeError("Команда gz не найдена. Подготовьте Gazebo Harmonic по инструкции.")

    session_id = uuid4().hex
    os.environ["GZ_PARTITION"] = f"operator-pendulum-{session_id}"
    os.environ["GZ_IP"] = "127.0.0.1"
    os.environ.pop("GZ_RELAY", None)

    ball = VehicleV2(
        id="pendulum-bob", label="Груз маятника", source="simulation",
        observed_at=None, position=None, heading_deg=None, speed_mps=None, battery_pct=None, link_pct=None,
    )
    repository = InMemoryVehicleRepositoryV2(VehiclesSnapshotV2(
        schema_version=2, stream_id=session_id, sequence=0, vehicles=(ball,),
    ))

    def publish(point):
        if not (math.isfinite(point.x) and math.isfinite(point.y)):
            return
        repository.replace(ball.model_copy(update={
            "position": Position(x_m=point.x, y_m=point.y),
            "observed_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }))

    loop = asyncio.get_running_loop()
    stop = asyncio.Event()
    # QProcess closes its write channel on stop. Losing the parent also closes the pipe.
    loop.add_reader(sys.stdin.fileno(), stop.set)
    try:
        async with odometry(session_id, publish) as watching:
            process = await asyncio.create_subprocess_exec(
                gz, "sim", "--force-version", "8", "-s", "-r", "-v", "1", str(WORLD),
                stdin=asyncio.subprocess.DEVNULL, stdout=sys.stderr,
            )
            try:
                await serve(repository, process, stop, watching)
            finally:
                await stop_process(process)
    finally:
        loop.remove_reader(sys.stdin.fileno())


async def serve(repository, process, stop, watching):
    server = uvicorn.Server(uvicorn.Config(
        create_app(simulation_repository=repository), ws="websockets-sansio", access_log=False,
        log_level="warning", timeout_graceful_shutdown=1,
    ))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        serving = asyncio.create_task(server.serve(sockets=[listener]))
        exited = asyncio.create_task(process.wait())
        stopped = asyncio.create_task(stop.wait())
        try:
            report(port=listener.getsockname()[1])
            tasks = [serving, exited, stopped]
            if watching is not None:
                tasks.append(watching)
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            if watching in done and not stop.is_set():
                await watching
            if exited in done and not stop.is_set():
                raise RuntimeError(f"Gazebo завершился. Код {process.returncode}.")
            if serving in done and not stop.is_set():
                raise RuntimeError("Локальный Dashboard завершился.")
        finally:
            server.should_exit = True
            for task in (stopped, exited):
                task.cancel()
            await asyncio.gather(stopped, exited, return_exceptions=True)
            await serving


def main():
    try:
        asyncio.run(run())
    except (OSError, RuntimeError) as error:
        report(error=str(error))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
