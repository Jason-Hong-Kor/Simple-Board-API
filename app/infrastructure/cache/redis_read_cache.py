import json
import logging
from typing import Any

from redis import Redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)


class RedisReadCache:
    def __init__(self, client: Redis) -> None:
        self._client = client

    def get_json(self, key: str) -> Any | None:
        try:
            raw = self._client.get(key)
        except RedisError as exc:
            logger.warning("캐시 조회 실패, DB로 조회합니다. key=%s error=%s", key, exc)
            return None
        if raw is None:
            return None
        return json.loads(raw)

    def set_json(self, key: str, value: Any, ttl_seconds: int) -> None:
        try:
            self._client.set(key, json.dumps(value), ex=ttl_seconds)
        except RedisError as exc:
            logger.warning("캐시 저장 실패. key=%s error=%s", key, exc)

    def delete(self, key: str) -> None:
        try:
            self._client.delete(key)
        except RedisError as exc:
            logger.warning("캐시 무효화 실패, 이전 값이 TTL까지 남을 수 있습니다. key=%s error=%s", key, exc)

    def get_int(self, key: str) -> int:
        try:
            raw = self._client.get(key)
        except RedisError as exc:
            logger.warning("캐시 version 조회 실패, 0으로 간주합니다. key=%s error=%s", key, exc)
            return 0
        if raw is None:
            return 0
        return int(raw)

    def increment(self, key: str) -> int:
        try:
            return int(self._client.incr(key))
        except RedisError as exc:
            logger.warning("캐시 version 증가 실패, 이전 값이 TTL까지 남을 수 있습니다. key=%s error=%s", key, exc)
            return 0
