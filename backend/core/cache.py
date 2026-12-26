import json
import logging
from typing import Any

from redis import Redis
from redis.exceptions import RedisError
from backend.core.redis_resilience import CircuitOpenError, ResilientRedis


logger = logging.getLogger(__name__)


class RedisCache:

    def __init__(self, client: Redis | ResilientRedis):
        self._client = client

    def get(self, key: str) -> dict[str, Any] | None:
        try:
            value = self._client.get(key)

            if value is None:
                logger.debug("Cache MISS: %s", key)
                return None

            data = json.loads(value)

            if not isinstance(data, dict):
                logger.warning("Invalid cache value: %s", key)
                return None

            logger.debug("Cache HIT: %s", key)
            return data

        except CircuitOpenError:
            return None
        except (RedisError, ValueError) as exc:
            logger.warning("Cache read failed: %s", exc)
            return None

    def set(
        self,
        key: str,
        value: dict[str, Any],
        ttl: int = 300,
    ) -> bool:

        if ttl <= 0:
            raise ValueError("TTL must be positive")

        try:
            return bool(
                self._client.set(
                    key,
                    json.dumps(value),
                    ex=ttl,
                )
            )

        except CircuitOpenError:
            return False
        except (RedisError, TypeError, ValueError) as exc:
            logger.warning("Cache write failed: %s", exc)
            return False

    def delete(self, key: str) -> bool:
        try:
            return self._client.delete(key) > 0

        except RedisError as exc:
            logger.warning("Cache delete failed: %s", exc)
            return False

def get_cache() -> RedisCache:
    from backend.core.redis_client import get_resilient_redis_client

    return RedisCache(get_resilient_redis_client("incident_cache"))
