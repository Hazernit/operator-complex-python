"""HTTP-интерфейс Dashboard v1."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict

from ..errors import ApiError
from .models import VehiclesSnapshot
from .service import VehicleService


router = APIRouter(prefix="/api/v1", tags=["Dashboard v1"])


class SnapshotQuery(BaseModel):
    """REST всегда возвращает полный снимок без фильтров и параметров подписки."""

    model_config = ConfigDict(extra="forbid")


def get_vehicle_service(request: Request) -> VehicleService:
    return VehicleService(request.app.state.vehicle_repository)


@router.get(
    "/vehicles",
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
    response: Response,
    query: Annotated[SnapshotQuery, Query()],
    service: Annotated[VehicleService, Depends(get_vehicle_service)],
) -> VehiclesSnapshot:
    """Без параметров. Время задано в UTC на часах воспроизведения.
    Отсутствующие показания равны null. Нулевые значения сохраняются.
    """
    response.headers["Cache-Control"] = "no-store"
    return service.get_snapshot()
