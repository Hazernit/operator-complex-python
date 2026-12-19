"""Версионированные записи Dashboard. Пропущенное показание передаётся как null."""

from datetime import datetime
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator


def _require_nonblank_identifier(value: str) -> str:
    # Match the Dashboard client and the Python implementation of the shared schema.
    if not value.strip():
        raise ValueError("Идентификатор должен содержать непробельный символ")
    return value


Identifier = Annotated[str, Field(pattern=r"\S"), AfterValidator(_require_nonblank_identifier)]
Percent = Annotated[float, Field(ge=0, le=100)]
UtcTimestamp = Annotated[str, Field(
    pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}([.][0-9]+)?Z$",
    json_schema_extra={"format": "date-time"},
)]


class _Record(BaseModel):
    model_config = ConfigDict(
        strict=True, frozen=True, extra="ignore", allow_inf_nan=False, revalidate_instances="always",
    )


class Position(_Record):
    """Координаты в метрах на локальной учебной сцене."""

    x_m: float
    y_m: float


class _Vehicle(_Record):
    id: Identifier
    label: str
    source: str
    observed_at: UtcTimestamp | None
    position: Position | None
    heading_deg: Annotated[float, Field(ge=0, lt=360)] | None
    speed_mps: Annotated[float, Field(ge=0)] | None
    battery_pct: Percent | None
    link_pct: Percent | None

    @field_validator("label")
    @classmethod
    def check_label_encoding(cls, value: str) -> str:
        # A Python source can supply lone surrogates that cannot be sent as UTF-8 JSON.
        value.encode("utf-8")
        return value

    @field_validator("observed_at")
    @classmethod
    def check_calendar_date(cls, value: str | None) -> str | None:
        if value is not None:
            datetime.fromisoformat(value)
        return value


class Vehicle(_Vehicle):
    source: Literal["fixture", "recording"]


class VehicleV2(_Vehicle):
    source: Literal["fixture", "recording", "simulation"]


class _StreamDocument(_Record):
    schema_version: int
    stream_id: Identifier

    @field_validator("schema_version", mode="before")
    @classmethod
    def require_integer_version(cls, value: object) -> int:
        # Literal[1] в Python также совпадает с True и 1.0.
        if type(value) is not int:
            raise ValueError("schema_version должна быть целым числом")
        return value


VehicleType = TypeVar("VehicleType", bound=_Vehicle)


class _VehiclesSnapshot(_StreamDocument, Generic[VehicleType]):
    sequence: int = Field(ge=0, description="Последнее изменение в рамках stream_id")
    vehicles: tuple[VehicleType, ...] = Field(json_schema_extra={"uniqueItems": True})

    @field_validator("vehicles", mode="before")
    @classmethod
    def freeze_array(cls, value: object) -> object:
        return tuple(value) if isinstance(value, list) else value

    @field_validator("vehicles")
    @classmethod
    def unique_ids(cls, vehicles: tuple[VehicleType, ...]) -> tuple[VehicleType, ...]:
        if len({vehicle.id for vehicle in vehicles}) != len(vehicles):
            raise ValueError("В снимке повторяется id")
        return vehicles


class VehiclesSnapshot(_VehiclesSnapshot[Vehicle]):
    schema_version: Literal[1]


class VehiclesSnapshotV2(_VehiclesSnapshot[VehicleV2]):
    schema_version: Literal[2]


class _VehicleUpdate(_StreamDocument, Generic[VehicleType]):
    type: Literal["vehicle_update"] = "vehicle_update"
    sequence: int = Field(ge=0)
    vehicle: VehicleType


class VehicleUpdate(_VehicleUpdate[Vehicle]):
    schema_version: Literal[1]


class VehicleUpdateV2(_VehicleUpdate[VehicleV2]):
    schema_version: Literal[2]


class _ResyncRequired(_StreamDocument):
    type: Literal["resync_required"] = "resync_required"
    reason: Literal["cursor_unavailable"] = "cursor_unavailable"


class ResyncRequired(_ResyncRequired):
    schema_version: Literal[1]


class ResyncRequiredV2(_ResyncRequired):
    schema_version: Literal[2]
