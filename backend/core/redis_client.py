import os
from functools import lru_cache
from threading import RLock
from typing import Literal

from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from backend.core.config import Settings, get_settings
from backend.core.redis_resilience import RedisCircuitBreaker, ResilientRedis

# The first dependency resolution can happen in multiple worker threads.
_client_lock = RLock()
_clients: dict[str, ResilientRedis] = {}


def _new_redis_client(settings: Settings, redis_url: str) -> Redis:
    return Redis.from_url(
        redis_url,
        decode_responses=True,
        socket_connect_timeout=settings.redis_connect_timeout_seconds,
        socket_timeout=settings.redis_socket_timeout_seconds,
        max_connections=settings.redis_max_connections,
        # A Lua rate-limit command might have executed before a timeout.
        # Transparent replay is therefore intentionally disabled.
        retry=Retry(NoBackoff(), 0),
    )


@lru_cache(maxsize=1)
def _get_redis_client() -> Redis:
    return _new_redis_client(
        get_settings(), os.getenv("REDIS_URL", "redis://localhost:6379/0")
    )


def get_redis_client() -> Redis:
    # lru_cache alone can run the factory more than once on concurrent misses.
    with _client_lock:
        return _get_redis_client()


def make_redis_breaker(workload: str) -> RedisCircuitBreaker:
    settings = get_settings()
    return RedisCircuitBreaker(
        workload=workload,
        failure_threshold=settings.redis_breaker_failure_threshold,
        recovery_seconds=settings.redis_breaker_recovery_seconds,
    )


def get_resilient_redis_client(
    workload: Literal["incident_cache", "session_revocation"],
) -> ResilientRedis:
    # Cache and revocation have independent circuit state, same raw pool.
    with _client_lock:
        if workload not in _clients:
            _clients[workload] = ResilientRedis(
                get_redis_client(), make_redis_breaker(workload)
            )
        return _clients[workload]
