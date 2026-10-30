import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app.domain.errors import TooManyRequests
from app.infrastructure.security.redis_login_attempt_limiter import RedisLoginAttemptLimiter

pytestmark = pytest.mark.unit


class _MemoryRedis:
    def __init__(self) -> None:
        self.values: dict[str, int] = {}
        self.expires: dict[str, int] = {}

    def get(self, key: str) -> str | None:
        if key not in self.values:
            return None
        return str(self.values[key])

    def delete(self, key: str) -> int:
        self.expires.pop(key, None)
        return 1 if self.values.pop(key, None) is not None else 0

    def register_script(self, _script: str):
        def increment_within_window(keys: list[str], args: list[int]) -> int:
            key = keys[0]
            self.values[key] = self.values.get(key, 0) + 1
            if self.values[key] == 1:
                self.expires[key] = int(args[0])
            return self.values[key]

        return increment_within_window


class _DownRedis:
    def get(self, key: str) -> str | None:
        raise RedisConnectionError("down")

    def delete(self, key: str) -> int:
        raise RedisConnectionError("down")

    def register_script(self, _script: str):
        def increment_within_window(keys: list[str], args: list[int]) -> int:
            raise RedisConnectionError("down")

        return increment_within_window


def test_login_attempts_are_counted_per_ip_and_email() -> None:
    redis = _MemoryRedis()
    limiter = RedisLoginAttemptLimiter(redis, limit=2, window_seconds=60)  # type: ignore[arg-type]

    limiter.record_failure("1.1.1.1", "A@Example.com")
    limiter.record_failure("1.1.1.1", "a@example.com")

    with pytest.raises(TooManyRequests):
        limiter.ensure_allowed("1.1.1.1", "a@example.com")
    assert redis.expires["auth:login:1.1.1.1:a@example.com"] == 60


def test_failures_from_another_ip_do_not_lock_the_account() -> None:
    limiter = RedisLoginAttemptLimiter(_MemoryRedis(), limit=2, window_seconds=60)  # type: ignore[arg-type]

    limiter.record_failure("6.6.6.6", "victim@example.com")
    limiter.record_failure("6.6.6.6", "victim@example.com")

    limiter.ensure_allowed("1.1.1.1", "victim@example.com")
    limiter.ensure_allowed("6.6.6.6", "other@example.com")


def test_reset_clears_accumulated_failures() -> None:
    redis = _MemoryRedis()
    limiter = RedisLoginAttemptLimiter(redis, limit=2, window_seconds=60)  # type: ignore[arg-type]
    limiter.record_failure("1.1.1.1", "a@example.com")

    limiter.reset("1.1.1.1", "A@example.com")
    limiter.record_failure("1.1.1.1", "a@example.com")

    limiter.ensure_allowed("1.1.1.1", "a@example.com")
    assert redis.values["auth:login:1.1.1.1:a@example.com"] == 1


def test_login_attempts_stay_open_when_redis_is_down() -> None:
    limiter = RedisLoginAttemptLimiter(_DownRedis(), limit=1, window_seconds=60)  # type: ignore[arg-type]

    limiter.ensure_allowed("1.1.1.1", "a@example.com")
    limiter.record_failure("1.1.1.1", "a@example.com")
    limiter.reset("1.1.1.1", "a@example.com")
