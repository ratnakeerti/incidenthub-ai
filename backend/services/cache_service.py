import json
import logging
from random import randint
from typing import Any

from redis import Redis
from redis.exceptions import RedisError
from backend.core.redis_resilience import CircuitOpenError, ResilientRedis


logger = logging.getLogger(__name__)


class CacheService:

    def __init__(
        self,
        redis_client: Redis | ResilientRedis,
        default_ttl: int = 300,
        ttl_jitter_seconds: int = 0,
    ) -> None:

        if default_ttl <= 0:
            raise ValueError("TTL must be positive")

        if ttl_jitter_seconds < 0:
            raise ValueError("TTL jitter must not be negative")

        self.redis = redis_client
        self.default_ttl = default_ttl
        self.ttl_jitter_seconds = ttl_jitter_seconds

    def _resolve_ttl(self, ttl: int | None) -> int:
        if ttl is not None:
            if ttl <= 0:
                raise ValueError("TTL must be positive")
            return ttl

        # Downward jitter: never exceed the configured default TTL.
        # Clamp the jitter so expiration always stays positive.
        spread = min(self.ttl_jitter_seconds, self.default_ttl - 1)
        return self.default_ttl - randint(0, spread) if spread else self.default_ttl

    def get(self, key: str) -> Any | None:

        try:
            value = self.redis.get(key)

            if value is None:
                logger.debug("Cache MISS: %s", key)
                return None

            result = json.loads(value)

            logger.debug("Cache HIT: %s", key)

            return result

        except CircuitOpenError:
            logger.debug("Incident cache read short-circuited")
            return None

        except (RedisError, ValueError):
            logger.warning(
                "Cache read failed: %s",
                key,
                exc_info=True,
            )
            return None

    def set(
        self,
        key: str,
        value: Any,
        ttl: int | None = None,
    ) -> bool:

        expiration = self._resolve_ttl(ttl)

        try:
            result = bool(
                self.redis.set(
                    key,
                    json.dumps(value),
                    ex=expiration,
                )
            )
            if result:
                logger.debug("Cache SET: %s, ttl=%s", key, expiration)
            return result

        except CircuitOpenError:
            logger.debug("Incident cache fill short-circuited")
            return False

        except (RedisError, TypeError, ValueError):
            logger.warning(
                "Cache write failed: %s",
                key,
                exc_info=True,
            )
            return False

    def delete(self, key: str) -> bool:

        try:
            self.redis.delete(key)
            return True

        except RedisError:
            logger.warning(
                "Cache deletion failed: %s",
                key,
                exc_info=True,
            )
            return False
