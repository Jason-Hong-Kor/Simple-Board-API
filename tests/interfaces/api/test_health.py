import pytest
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError as RedisConnectionError

from app.infrastructure.config import Settings
from app.interfaces.api.health import database_ready, redis_ready
from app.main import create_app

pytestmark = pytest.mark.unit


class _BrokenEngine:
    def connect(self) -> None:
        raise RuntimeError("down")


class _DownRedis:
    def ping(self) -> bool:
        raise RedisConnectionError("down")


def test_dependency_probes_fail_closed_to_false() -> None:
    assert database_ready(_BrokenEngine()) is False  # type: ignore[arg-type]
    assert redis_ready(_DownRedis()) is False  # type: ignore[arg-type]


def test_health_reports_ok_or_unavailable(monkeypatch) -> None:
    monkeypatch.setattr("app.interfaces.api.router.database_ready", lambda _engine: True)
    monkeypatch.setattr("app.interfaces.api.router.redis_ready", lambda _client: True)
    application = create_app(
        Settings(
            database_url="postgresql+psycopg://developer:devpassword@127.0.0.1:1/none",
            redis_url="redis://127.0.0.1:1/0",
            jwt_secret="0123456789abcdef0123456789abcdef",
        )
    )

    with TestClient(application) as client:
        ok = client.get("/health")
    assert ok.status_code == 200
    assert ok.json() == {"status": "ok"}

    monkeypatch.setattr("app.interfaces.api.router.redis_ready", lambda _client: False)
    with TestClient(application) as client:
        down = client.get("/health")
    assert down.status_code == 503
    assert down.json() == {"status": "unavailable"}

    application.state.engine.dispose()
    application.state.redis.close()
