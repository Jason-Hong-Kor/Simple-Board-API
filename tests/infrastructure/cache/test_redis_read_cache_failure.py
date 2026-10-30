import logging

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app.infrastructure.cache.redis_read_cache import RedisReadCache

pytestmark = pytest.mark.unit


class _DownRedis:
    def get(self, key: str) -> str | None:
        raise RedisConnectionError("down")

    def set(self, key: str, value: str, ex: int | None = None) -> bool:
        raise RedisConnectionError("down")

    def delete(self, key: str) -> int:
        raise RedisConnectionError("down")

    def incr(self, key: str) -> int:
        raise RedisConnectionError("down")


def test_read_cache_skips_a_down_redis() -> None:
    cache = RedisReadCache(_DownRedis())  # type: ignore[arg-type]

    assert cache.get_json("board:1") is None
    assert cache.get_int("board:1:version") == 0
    cache.set_json("board:1", {"ok": True}, 10)
    cache.delete("board:1")
    assert cache.increment("board:1:version") == 0


def test_failed_invalidation_is_logged_as_a_warning(caplog) -> None:
    cache = RedisReadCache(_DownRedis())  # type: ignore[arg-type]

    with caplog.at_level(logging.WARNING, logger="app.infrastructure.cache.redis_read_cache"):
        cache.increment("post:1:version")

    assert any(
        record.levelno == logging.WARNING and "post:1:version" in record.getMessage() for record in caplog.records
    )
