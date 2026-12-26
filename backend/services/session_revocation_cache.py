"""Best-effort deny-only cache. MySQL remains authoritative."""
from datetime import datetime, timezone
import logging
from math import ceil

from redis import Redis
from redis.exceptions import RedisError
from backend.core.redis_resilience import CircuitOpenError, ResilientRedis

from backend.core.cache_keys import CacheKeys

logger = logging.getLogger(__name__)


class SessionRevocationCache:
    def __init__(self, redis_client: Redis | ResilientRedis):
        self.redis = redis_client

    def is_revoked(self, user_id: int, session_id: str) -> bool:
        key = CacheKeys.revoked_session(user_id, session_id)
        try:
            revoked = bool(self.redis.exists(key))
            if revoked:
                logger.debug("Session revocation cache HIT")
            return revoked
        except CircuitOpenError:
            logger.debug("Session revocation lookup short-circuited; checking MySQL")
            return False
        except RedisError:
            # False means "not known revoked in cache", NOT "session valid".
            logger.warning("Session revocation cache unavailable; checking MySQL")
            return False

    def mark_revoked(
        self, user_id: int, session_id: str, expires_at: datetime
    ) -> None:
        # The existing MySQL model stores naive UTC timestamps.
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        ttl = ceil((expires_at - now).total_seconds())
        if ttl <= 0:
            return  # Expired families are already rejected by MySQL.

        key = CacheKeys.revoked_session(user_id, session_id)
        try:
            self.redis.set(key, "1", ex=ttl)
            logger.debug("Session revocation cache WRITE")
        except CircuitOpenError:
            logger.debug("Session revocation marker short-circuited; MySQL remains authoritative")
        except RedisError:
            # The caller must have committed durable revocation first.
            logger.warning("Session revocation cache write failed; MySQL remains authoritative")
