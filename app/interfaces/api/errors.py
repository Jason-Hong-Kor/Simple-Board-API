from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError

from app.domain.errors import (
    BoardNameAlreadyExists,
    DependencyUnavailable,
    DomainError,
    EmailAlreadyExists,
    EmptyUpdate,
    Forbidden,
    InvalidCredentials,
    NotFound,
    TooManyRequests,
    Unauthenticated,
)

_STATUS_CODES: dict[type[DomainError], int] = {
    EmailAlreadyExists: 409,
    BoardNameAlreadyExists: 409,
    InvalidCredentials: 401,
    Unauthenticated: 401,
    Forbidden: 403,
    NotFound: 404,
    EmptyUpdate: 422,
    TooManyRequests: 429,
    DependencyUnavailable: 503,
}


def register_exception_handlers(app: FastAPI) -> None:
    for error_type, status_code in _STATUS_CODES.items():
        app.add_exception_handler(error_type, _domain_handler(status_code))
    app.add_exception_handler(DomainError, _domain_handler(400))
    # 연결 실패만 503으로 바꾼다. 제약 위반 같은 다른 DB 오류는 버그이므로 500으로 남긴다.
    for error_type in (OperationalError, InterfaceError):
        app.add_exception_handler(error_type, _database_unavailable)


def _domain_handler(status_code: int):
    async def handler(_: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=status_code, content={"detail": exc.detail})

    return handler


async def _database_unavailable(_: Request, __: Exception) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": DependencyUnavailable().detail})
