"""HTTP boundary for the local recording index. No user-supplied file access."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict

from .errors import ApiError
from .recordings import Recording, RecordingCatalog, RecordingId, RecordingRepository


class _NoFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")


def recordings_router(repository: RecordingRepository) -> APIRouter:
    router = APIRouter(
        prefix="/api/v1/recordings", tags=["Учебные записи"],
        responses={422: {"model": ApiError}, 500: {"model": ApiError}},
    )

    @router.get("", summary="Получить каталог учебных записей", response_model_exclude_none=True)
    def catalog(response: Response, query: Annotated[_NoFilters, Query()]) -> RecordingCatalog:
        """В audits могут входить локальные протоколы сверки rosbag2. Пути клиента не принимаются."""
        response.headers["Cache-Control"] = "no-store"
        return repository.catalog()

    @router.get("/{recording_id}", summary="Получить описание записи", responses={404: {"model": ApiError}})
    def detail(
        recording_id: RecordingId, response: Response, query: Annotated[_NoFilters, Query()],
    ) -> Recording:
        """Поле file содержит имя учебного ресурса. Маршрут не раздаёт файлы."""
        record = repository.get(recording_id)
        if record is None:
            raise HTTPException(404, "Запись не найдена")
        if record.id != recording_id:
            raise ValueError("ID записи не совпадает с запросом")
        response.headers["Cache-Control"] = "no-store"
        return record

    return router
