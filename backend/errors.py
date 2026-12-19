"""Ошибки API не раскрывают исходные записи и исключения хранилища."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .vehicles.service import InvalidSnapshot, SourceUnavailable


class ApiError(BaseModel):
    detail: str


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": "Некорректные параметры запроса"})

    @app.exception_handler(InvalidSnapshot)
    async def invalid_snapshot(request: Request, error: InvalidSnapshot) -> JSONResponse:
        return JSONResponse(status_code=500, content={"detail": "Некорректный снимок источника"})

    @app.exception_handler(SourceUnavailable)
    async def source_unavailable(request: Request, error: SourceUnavailable) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": "Учебный источник недоступен"})

    @app.exception_handler(Exception)
    async def internal_error(request: Request, error: Exception) -> JSONResponse:
        return JSONResponse(status_code=500, content={"detail": "Внутренняя ошибка сервера"})
