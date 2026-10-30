import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError, OperationalError

from app.interfaces.api.errors import register_exception_handlers

pytestmark = pytest.mark.unit


def _app_raising(error: Exception) -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)

    @application.get("/boom")
    def boom() -> None:
        raise error

    return application


def test_database_connection_failure_is_503() -> None:
    application = _app_raising(OperationalError("SELECT 1", {}, Exception("connection refused")))

    with TestClient(application) as client:
        response = client.get("/boom")

    assert response.status_code == 503
    assert response.json() == {"detail": "요청을 처리할 수 없습니다."}


def test_other_database_errors_stay_500() -> None:
    application = _app_raising(IntegrityError("INSERT", {}, Exception("duplicate")))

    with TestClient(application, raise_server_exceptions=False) as client:
        response = client.get("/boom")

    assert response.status_code == 500
