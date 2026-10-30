from redis import Redis
from redis.exceptions import RedisError

from app.domain.errors import DependencyUnavailable

REVOKED_KEY_PREFIX = "auth:revoked:"


class RedisTokenRevocationStore:
    def __init__(self, client: Redis) -> None:
        self._client = client

    def revoke(self, jti: str, ttl_seconds: int) -> None:
        if ttl_seconds <= 0:
            return
        try:
            self._client.set(f"{REVOKED_KEY_PREFIX}{jti}", "1", ex=ttl_seconds)
        except RedisError as exc:
            raise DependencyUnavailable() from exc

    def is_revoked(self, jti: str) -> bool:
        try:
            return bool(self._client.exists(f"{REVOKED_KEY_PREFIX}{jti}"))
        except RedisError as exc:
            raise DependencyUnavailable() from exc

    def try_revoke(self, jti: str, ttl_seconds: int) -> bool:
        if ttl_seconds <= 0:
            return False
        try:
            stored = self._client.set(f"{REVOKED_KEY_PREFIX}{jti}", "1", ex=ttl_seconds, nx=True)
        except RedisError as exc:
            raise DependencyUnavailable() from exc
        return bool(stored)
