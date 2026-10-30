import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app.domain.errors import DependencyUnavailable
from app.infrastructure.security.redis_token_revocation_store import RedisTokenRevocationStore

pytestmark = pytest.mark.unit


class _MemoryRedis:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def set(self, key: str, value: str, ex: int | None = None, nx: bool = False) -> bool | None:
        if nx and key in self.values:
            return None
        self.values[key] = value
        return True

    def exists(self, key: str) -> int:
        return int(key in self.values)


class _DownRedis:
    def set(self, key: str, value: str, ex: int | None = None, nx: bool = False) -> bool:
        raise RedisConnectionError("down")

    def exists(self, key: str) -> int:
        raise RedisConnectionError("down")


def test_try_revoke_succeeds_once() -> None:
    store = RedisTokenRevocationStore(_MemoryRedis())  # type: ignore[arg-type]

    assert store.try_revoke("jti-1", 30) is True
    assert store.is_revoked("jti-1") is True
    assert store.try_revoke("jti-1", 30) is False


def test_revocation_store_fails_closed_when_redis_is_down() -> None:
    store = RedisTokenRevocationStore(_DownRedis())  # type: ignore[arg-type]

    with pytest.raises(DependencyUnavailable):
        store.is_revoked("jti-1")
    with pytest.raises(DependencyUnavailable):
        store.try_revoke("jti-1", 30)
    with pytest.raises(DependencyUnavailable):
        store.revoke("jti-1", 30)
