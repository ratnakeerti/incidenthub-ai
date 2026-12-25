import json
import logging
from typing import Any

from redis import Redis
from redis.exceptions import RedisError


logger = logging.getLogger(__name__)


class CacheService:

    def __init__(
        self,
        redis_client: Redis,
        default_ttl: int = 300,
    ) -> None:

        if default_ttl <= 0:
            raise ValueError("TTL must be positive")

        self.redis = redis_client
        self.default_ttl = default_ttl

    def get(self, key: str) -> Any | None:

        try:
            value = self.redis.get(key)

            if value is None:
                logger.debug("Cache MISS: %s", key)
                return None

            result = json.loads(value)

            logger.debug("Cache HIT: %s", key)

            return result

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

        expiration = (
            self.default_ttl
            if ttl is None
            else ttl
        )

        if expiration <= 0:
            raise ValueError("TTL must be positive")

        try:
            return bool(
                self.redis.set(
                    key,
                    json.dumps(value),
                    ex=expiration,
                )
            )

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