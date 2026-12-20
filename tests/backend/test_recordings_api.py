"""The installed API and offline Web catalog share the same bounded wire format."""

import json
from pathlib import Path

import httpx
import pytest

from backend.main import create_app
from backend.recordings import InMemoryRecordings, MAX_CATALOG_BYTES


ROOT = Path(__file__).resolve().parents[2]
WEB = json.loads((ROOT / "frontend/web/src/data/demo-recordings.json").read_text(encoding="utf-8"))
PATH = "/api/v1/recordings"


@pytest.fixture
def anyio_backend():
    return "asyncio"


def client(**kwargs):
    transport = httpx.ASGITransport(app=create_app(**kwargs), raise_app_exceptions=False)
    return httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1")


@pytest.mark.anyio
async def test_index_and_details_match_the_actual_web_catalog():
    async with client() as api:
        response = await api.get(PATH)
        assert response.status_code == 200 and response.json() == WEB
        assert response.headers["cache-control"] == "no-store"
        for record in WEB["recordings"]:
            assert (ROOT / "examples" / record["file"]).is_file()
            response = await api.get(f"{PATH}/{record['id']}")
            assert response.status_code == 200 and response.json() == record
            assert response.headers["cache-control"] == "no-store"
        spec = (await api.get("/openapi.json")).json()["paths"]
        for path in (PATH, PATH + "/{recording_id}"):
            assert set(spec[path]) == {"get"}
            assert set(spec[path]["get"]["responses"]) == (
                {"200", "422", "500"} | ({"404"} if path != PATH else set())
            )
        assert (await api.post(PATH)).status_code == 405
        assert (await api.get(PATH + "/missing")).status_code == 404
        for suffix in ("?path=secret", "/a?file=secret", "/a.txt", "/" + "x" * 65, "/%20"):
            response = await api.get(PATH + suffix)
            assert response.status_code == 422 and "secret" not in response.text


@pytest.mark.anyio
async def test_empty_catalog_and_broken_source():
    empty = InMemoryRecordings(b'{"schemaVersion":1,"recordings":[]}')
    async with client(recordings=empty) as api:
        assert (await api.get(PATH)).json()["recordings"] == []
        assert (await api.get(PATH + "/lidar-room")).status_code == 404

    class Broken:
        def catalog(self):
            raise OSError("private filename")

        def get(self, recording_id):
            return InMemoryRecordings.packaged().get("lidar-room")

    async with client(recordings=Broken()) as api:
        for path in (PATH, PATH + "/sonar-route"):
            response = await api.get(path)
            assert response.status_code == 500
            assert response.json() == {"detail": "Внутренняя ошибка сервера"}


@pytest.mark.parametrize("change", [
    {"sensors": ["sonar", "sonar"]}, {"frameCount": True}, {"durationSeconds": -1},
    {"durationSeconds": float("inf")}, {"id": "../etc"}, {"file": "../readme.txt"},
    {"title": " "}, {"unknown": 42}, {"sensors": []}, {"frameCount": 1_000_001},
])
def test_invalid_metadata_is_rejected(change):
    row = WEB["recordings"][0] | change
    with pytest.raises(ValueError):
        InMemoryRecordings(json.dumps({"schemaVersion": 1, "recordings": [row]}).encode())


def test_limits_duplicates_and_version():
    row = WEB["recordings"][0]
    for payload in [
        b" " * (MAX_CATALOG_BYTES + 1), b"{}", b'{"schemaVersion":true,"recordings":[]}',
        json.dumps(WEB | {"recordings": [row, row]}).encode(),
        json.dumps(WEB | {"recordings": [row | {"id": str(i)} for i in range(501)]}).encode(),
    ]:
        with pytest.raises(ValueError):
            InMemoryRecordings(payload)
