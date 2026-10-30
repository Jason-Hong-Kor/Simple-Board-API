import os

os.environ.setdefault("JWT_SECRET", "0123456789abcdef0123456789abcdef")

from collections.abc import AsyncIterator, Generator

import httpx
import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from urllib.parse import urlsplit, urlunsplit

from psycopg import sql
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.infrastructure.config import get_settings

ROOT = os.path.dirname(os.path.dirname(__file__))
TEST_REDIS_DB = "1"
TEST_KIND_MARKERS = ("unit", "integration")


# -m 필터가 테스트를 걸러내기 전에 검사해야 마커가 빠진 테스트도 잡힌다.
@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """모든 테스트가 unit, integration 중 정확히 하나의 마커를 갖도록 강제한다.

    마커가 없으면 `-m unit`과 `-m integration` 어느 쪽에서도 실행되지 않고 조용히 빠지기 때문이다.
    """
    invalid = [
        f"{item.nodeid}: {kinds or '마커 없음'}"
        for item in items
        if len(kinds := [name for name in TEST_KIND_MARKERS if item.get_closest_marker(name)]) != 1
    ]
    if invalid:
        raise pytest.UsageError(
            "테스트에는 unit 또는 integration 마커 중 하나만 붙여야 합니다. "
            "모듈 상단에 `pytestmark = pytest.mark.unit`처럼 지정하세요.\n" + "\n".join(invalid)
        )


def _test_database_url() -> str:
    url = make_url(get_settings().database_url)
    return url.set(database=f"{url.database}_test").render_as_string(hide_password=False)


def _test_redis_url() -> str:
    parts = urlsplit(get_settings().redis_url)
    return urlunsplit(parts._replace(path=f"/{TEST_REDIS_DB}"))


TEST_DATABASE_URL = _test_database_url()
TEST_REDIS_URL = _test_redis_url()


def _ensure_test_database() -> None:
    test_url = make_url(TEST_DATABASE_URL)
    admin_url = test_url.set(drivername="postgresql", database="postgres").render_as_string(hide_password=False)
    with psycopg.connect(admin_url, autocommit=True) as connection:
        exists = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (test_url.database,)
        ).fetchone()
        if exists is None:
            connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(test_url.database)))


def _migrate() -> None:
    previous = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    try:
        config = Config(os.path.join(ROOT, "alembic.ini"))
        command.upgrade(config, "head")
    finally:
        if previous is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous


@pytest.fixture(scope="session")
def app():
    _ensure_test_database()
    _migrate()
    from app.infrastructure.config import Settings
    from app.main import create_app

    application = create_app(
        Settings(
            database_url=TEST_DATABASE_URL,
            redis_url=TEST_REDIS_URL,
            jwt_secret="0123456789abcdef0123456789abcdef",
        )
    )
    yield application
    application.state.engine.dispose()
    application.state.redis.close()


@pytest.fixture
def clean_storage(app) -> Generator[None, None, None]:
    session = app.state.session_factory()
    session.execute(text('TRUNCATE TABLE post, board, "user" RESTART IDENTITY CASCADE'))
    session.commit()
    session.close()
    app.state.redis.flushdb()
    yield


@pytest.fixture
def client(app, clean_storage) -> Generator[TestClient, None, None]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
async def async_client(app, clean_storage) -> AsyncIterator[httpx.AsyncClient]:
    """포트를 열지 않고 ASGI 앱을 직접 호출한다."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


@pytest.fixture
def db_session(app, clean_storage) -> Generator[Session, None, None]:
    session = app.state.session_factory()
    try:
        yield session
    finally:
        session.close()
