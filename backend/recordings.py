"""Read-only metadata for the packaged training catalog, independent of Qt and SQL."""

from importlib.resources import files
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

RecordingId = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]
MAX_CATALOG_BYTES = 256 * 1024


class _Document(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, frozen=True, allow_inf_nan=False, revalidate_instances="always",
    )


class Recording(_Document):
    id: RecordingId
    title: str = Field(min_length=1, max_length=160, pattern=r"\S")
    file: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,100}\.txt$")
    sensors: tuple[Literal["lidar", "sonar"], ...] = Field(min_length=1, max_length=2)
    durationSeconds: float = Field(ge=0, le=86400)
    frameCount: int = Field(ge=1, le=1_000_000)

    @field_validator("sensors")
    @classmethod
    def unique_sensors(cls, value):
        if len(set(value)) != len(value):
            raise ValueError("Повторяющийся датчик")
        return value


Count = Annotated[int, Field(ge=0, le=2**53 - 1)]


class RecordingAudit(_Document):
    """Offline evidence, separate from the TXT frame count and from HTTP file access."""

    schemaVersion: Literal[1]
    storage: Literal["mcap", "sqlite3"]
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    readMessages: Count
    metadataMessages: Count
    topicMessages: Count
    fileMessages: Count
    consistent: bool

    @field_validator("schemaVersion", mode="before")
    @classmethod
    def integer_version(cls, value):
        if type(value) is not int:
            raise ValueError("Ожидается целая версия отчёта")
        return value

    @model_validator(mode="after")
    def derived_status(self):
        if self.consistent != (self.readMessages == self.metadataMessages == self.topicMessages == self.fileMessages):
            raise ValueError("Статус проверки не соответствует счётчикам")
        return self


class RecordingCatalog(_Document):
    schemaVersion: Literal[1]
    recordings: tuple[Recording, ...] = Field(max_length=500)
    audits: tuple[RecordingAudit, ...] | None = Field(default=None, max_length=32)

    @field_validator("schemaVersion", mode="before")
    @classmethod
    def integer_version(cls, value):
        if type(value) is not int:
            raise ValueError("Ожидается целая версия")
        return value

    @field_validator("recordings")
    @classmethod
    def unique_ids(cls, value):
        if len({item.id for item in value}) != len(value):
            raise ValueError("Повторяющийся ID записи")
        return value


class RecordingRepository(Protocol):
    def catalog(self) -> RecordingCatalog: ...
    def get(self, recording_id: str) -> Recording | None: ...


class InMemoryRecordings:
    def __init__(self, raw: bytes):
        if len(raw) > MAX_CATALOG_BYTES:
            raise ValueError("Превышен размер каталога")
        self._catalog = RecordingCatalog.model_validate_json(raw)
        self._records = {item.id: item for item in self._catalog.recordings}

    @classmethod
    def packaged(cls) -> "InMemoryRecordings":
        with files("backend").joinpath("demo-recordings.json").open("rb") as stream:
            return cls(stream.read(MAX_CATALOG_BYTES + 1))

    def catalog(self) -> RecordingCatalog:
        return self._catalog

    def get(self, recording_id: str) -> Recording | None:
        return self._records.get(recording_id)
