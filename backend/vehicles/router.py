"""HTTP-интерфейс для снимков Dashboard."""

from typing import Annotated

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, ConfigDict

from ..errors import ApiError
from .models import VehiclesSnapshot, VehiclesSnapshotV2
from .repository import VehicleRepository
from .service import VehicleService


class SnapshotQuery(BaseModel):
    """REST всегда возвращает полный снимок без фильтров и параметров подписки."""

    model_config = ConfigDict(extra="forbid")


def snapshot_router(
    repository: VehicleRepository, version: int, snapshot_model: type[VehiclesSnapshot | VehiclesSnapshotV2],
) -> APIRouter:
    router = APIRouter(prefix=f"/api/v{version}", tags=[f"Dashboard v{version}"])
    service = VehicleService(repository, snapshot_model)

    @router.get(
        "/vehicles",
        response_model=snapshot_model,
        summary="Получить снимок учебной сессии",
        responses={
            200: {
                "description": "Снимок и курсор одного состояния. Допустим пустой список.",
                "headers": {"Cache-Control": {"schema": {"type": "string", "const": "no-store"}}},
            },
            422: {"model": ApiError, "description": "Переданы неподдерживаемые параметры запроса"},
            500: {"model": ApiError, "description": "Некорректный снимок источника или внутренняя ошибка"},
            503: {"model": ApiError, "description": "Учебный источник недоступен"},
        },
    )
    def get_vehicles(
        response: Response, query: Annotated[SnapshotQuery, Query()],
    ) -> VehiclesSnapshot | VehiclesSnapshotV2:
        """Без параметров. Время задано в UTC. Отсутствующие показания равны null."""
        response.headers["Cache-Control"] = "no-store"
        return service.get_snapshot()

    return router
