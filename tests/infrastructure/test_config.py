import pytest
from pydantic import ValidationError

from app.infrastructure.config import Settings

pytestmark = pytest.mark.unit


def test_settings_require_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_reject_a_short_jwt_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(jwt_secret="x" * 31)


def test_settings_read_connection_urls_from_env_file_variables() -> None:
    settings = Settings()

    assert "${" not in settings.database_url
    assert "${" not in settings.redis_url
