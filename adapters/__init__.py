"""Read-only sources of fixed Dashboard v1 lessons."""

from hashlib import sha256
from pathlib import Path
from typing import Protocol, runtime_checkable


__all__ = ["PlatformAdapter", "MockUAV", "MockUGV", "MockUSV"]


@runtime_checkable
class PlatformAdapter(Protocol):
    """One platform and one complete, repeatable UTF-8 snapshot/updates document."""

    @property
    def platform_id(self) -> str: ...

    def read_recording(self) -> bytes: ...


class _FixedRecording:
    __slots__ = ()
    platform_id: str
    _filename: str
    _digest: str

    def read_recording(self) -> bytes:
        path = Path(__file__).with_name("fixtures") / self._filename
        # A Windows checkout may use CRLF. All other changes require a fixture review.
        payload = path.read_bytes().replace(b"\r\n", b"\n")
        if sha256(payload).hexdigest() != self._digest:
            raise ValueError(f"Изменилась учебная запись {self._filename}")
        return payload


class MockUAV(_FixedRecording):
    __slots__ = ()
    platform_id = "lesson-uav"
    _filename = "uav.json"
    _digest = "260cec76c5bb401433a7bab9bc29febdda481988d3b1ec966965020e9cb740e1"


class MockUGV(_FixedRecording):
    __slots__ = ()
    platform_id = "lesson-ugv"
    _filename = "ugv.json"
    _digest = "c2d354c089a24651c3cc083583069e3daff9152764ae4deb05a38726264af137"


class MockUSV(_FixedRecording):
    __slots__ = ()
    platform_id = "lesson-usv"
    _filename = "usv.json"
    _digest = "ca61420913e8d6e332e10c3f9025d4967e9251414131aa55b292eabd1311e8c2"
