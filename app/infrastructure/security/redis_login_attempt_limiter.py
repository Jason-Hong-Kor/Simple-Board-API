from redis import Redis
from redis.exceptions import RedisError

from app.domain.errors import TooManyRequests

# INCR과 EXPIRE 사이에서 실패하면 TTL 없는 카운터가 남아 영구 잠금이 되므로 한 번에 실행한다.
INCREMENT_WITHIN_WINDOW = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return count
"""


class RedisLoginAttemptLimiter:
    def __init__(self, client: Redis, *, limit: int, window_seconds: int) -> None:
        self._client = client
        self._limit = limit
        self._window_seconds = window_seconds
        self._increment_within_window = client.register_script(INCREMENT_WITHIN_WINDOW)

    def ensure_allowed(self, client_ip: str, email: str) -> None:
        try:
            raw = self._client.get(self._key(client_ip, email))
        except RedisError:
            return
        if raw is not None and int(raw) >= self._limit:
            raise TooManyRequests()

    def record_failure(self, client_ip: str, email: str) -> None:
        try:
            self._increment_within_window(keys=[self._key(client_ip, email)], args=[self._window_seconds])
        except RedisError:
            return

    def reset(self, client_ip: str, email: str) -> None:
        try:
            self._client.delete(self._key(client_ip, email))
        except RedisError:
            return

    def _key(self, client_ip: str, email: str) -> str:
        ip = client_ip.strip() or "unknown"
        return f"auth:login:{ip}:{email.strip().lower()}"
