"""rosbag2 metadata may disagree with the actual sequential read, e.g. 420 vs 840."""
import json

import httpx
import pytest

from backend.bag_audit import reconcile
from backend.main import create_app
from backend.recordings import InMemoryRecordings


@pytest.fixture
def anyio_backend():
    return "asyncio"


def metadata(kind, files=840):
    return {"storage_identifier": kind, "message_count": 420,
            "topics_with_message_count": [{"message_count": 240}, {"message_count": 180}],
            "files": [{"message_count": files}]}


@pytest.mark.parametrize("kind", ["mcap", "sqlite3"])
@pytest.mark.anyio
async def test_actual_message_count_retained_and_separate_from_frames(kind):
    audit = reconcile(metadata(kind), 420, "a"*64)
    assert audit["fileMessages"] == 840 and audit["readMessages"] == 420
    assert not audit["consistent"]
    assert reconcile(metadata(kind, 420), 420, "a"*64)["consistent"]
    raw = {"schemaVersion": 1, "recordings": [], "audits": [audit]}
    repo = InMemoryRecordings(json.dumps(raw).encode())
    transport = httpx.ASGITransport(app=create_app(recordings=repo))
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as api:
        result = await api.get("/api/v1/recordings")
        assert result.status_code == 200 and result.json() == raw
        assert (await api.get("/api/v1/recordings?path=test.db3")).status_code == 422


@pytest.mark.parametrize("change", [
    {"consistent": True}, {"readMessages": True}, {"metadataMessages": -1},
    {"topicMessages": 2**53}, {"storage": "plugin"}, {"fileMessages": "840"},
    {"schemaVersion": True}, {"sha256": "<html>"}, {"path": "/tmp/test.mcap"},
])
def test_bad_count_report_is_rejected(change):
    audit = reconcile(metadata("mcap"), 420, "b"*64)
    raw = {"schemaVersion": 1, "recordings": [], "audits": [audit | change]}
    with pytest.raises(ValueError):
        InMemoryRecordings(json.dumps(raw).encode())


@pytest.mark.parametrize("value", [-1, True, 2**53, 42.0])
def test_source_metadata_counts_must_be_nonnegative_integers(value):
    with pytest.raises(ValueError):
        reconcile(metadata("mcap", value), 420, "a"*64)
