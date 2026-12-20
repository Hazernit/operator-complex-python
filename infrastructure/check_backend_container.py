"""Check the running read-only Backend packaged for the container."""

import argparse
import asyncio
from http.client import HTTPConnection
from importlib.util import find_spec
import json
from urllib.parse import urlencode

from websockets.asyncio.client import connect


def request(port, path, *, status=200, method="GET"):
    client = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        client.request(method, path)
        with client.getresponse() as response:
            assert response.status == status, (method, path, response.status)
            assert response.headers.get_content_type() == "application/json", path
            return response.headers, json.load(response)
    finally:
        client.close()


async def check_websocket(port, stream_id):
    query = urlencode({"stream_id": stream_id, "after": 1})
    async with connect(
        f"ws://127.0.0.1:{port}/api/v1/telemetry/live?{query}",
        proxy=None,
        open_timeout=5,
        close_timeout=2,
    ) as socket:
        message = json.loads(await asyncio.wait_for(socket.recv(), timeout=5))
    assert message == {
        "schema_version": 1,
        "stream_id": stream_id,
        "type": "resync_required",
        "reason": "cursor_unavailable",
    }, message


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    port = parser.parse_args().port

    assert find_spec("operator_stub") is None
    assert find_spec("PySide6") is None
    headers, snapshot = request(port, "/api/v1/vehicles")
    assert headers["Cache-Control"] == "no-store"
    assert snapshot["schema_version"] == 1 and snapshot["sequence"] == 0
    assert {row["id"] for row in snapshot["vehicles"]} == {"fixture-uav", "fixture-ugv", "fixture-usv"}
    assert isinstance(snapshot["stream_id"], str) and snapshot["stream_id"]

    _, catalog = request(port, "/api/v1/recordings")
    assert catalog["schemaVersion"] == 1
    assert "lidar-room" in {item["id"] for item in catalog["recordings"]}
    _, recording = request(port, "/api/v1/recordings/lidar-room")
    assert recording["id"] == "lidar-room" and recording["sensors"] == ["lidar"]
    _, missing = request(port, "/api/v1/recordings/absent", status=404)
    assert missing == {"detail": "Запись не найдена"}
    headers, _ = request(port, "/api/v1/vehicles", method="POST", status=405)
    assert headers["Allow"] == "GET"
    _, invalid = request(port, "/api/v1/vehicles?after=12", status=422)
    assert invalid == {"detail": "Некорректные параметры запроса"}

    asyncio.run(check_websocket(port, snapshot["stream_id"]))
    print("Backend OK: readiness, snapshot, packaged recordings, HTTP errors, WebSocket resync")


if __name__ == "__main__":
    main()
