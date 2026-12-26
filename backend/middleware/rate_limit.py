import logging

from redis.exceptions import RedisError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware

from backend.core.config import get_settings
from backend.core.exception_handlers import rate_limit_error_response
from backend.core.exceptions import RateLimitExceededError, RateLimitUnavailableError
from backend.core.rate_limiter import FixedWindowRateLimiter, RedisFixedWindowRateLimiter
from backend.core.redis_client import get_redis_client, make_redis_breaker
from backend.core.redis_resilience import CircuitOpenError, ResilientRedis

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.settings = get_settings()

        if self.settings.rate_limit_backend == "redis":
            self.limiter = RedisFixedWindowRateLimiter(
                ResilientRedis(
                    get_redis_client(), make_redis_breaker("rate_limit")
                ),
                self.settings.rate_limit_window_seconds,
            )
        else:
            self.limiter = FixedWindowRateLimiter(
                self.settings.rate_limit_window_seconds,
            )

    def _check_ip_limits(self, path: str, client_ip: str) -> tuple[bool, int]:
        allowed, retry_after = self.limiter.allow(
            f"api:ip:{client_ip}",
            self.settings.rate_limit_requests,
        )
        if allowed and path in {
            "/api/v1/auth/login",
            "/api/v1/auth/refresh",
        }:
            allowed, retry_after = self.limiter.allow(
                f"auth:ip:{client_ip}",
                self.settings.auth_rate_limit_requests,
            )
        return allowed, retry_after

    async def dispatch(self, request, call_next):
        if not self.settings.rate_limit_enabled:
            return await call_next(request)

        path = request.url.path.rstrip("/")
        if request.method == "OPTIONS" or not path.startswith("/api/"):
            return await call_next(request)

        # Use the ASGI client's address, not arbitrary supplied headers.
        client_ip = request.client.host if request.client else "unknown"

        try:
            # redis-py is synchronous: don't block the ASGI event loop.
            allowed, retry_after = await run_in_threadpool(
                self._check_ip_limits, path, client_ip
            )
        except RedisError as exc:
            if isinstance(exc, CircuitOpenError):
                logger.debug("IP rate limiter circuit open")
            else:
                logger.warning("IP rate limiter unavailable")
            # Explicit fail-closed policy. No silent per-worker fallback.
            return rate_limit_error_response(RateLimitUnavailableError())

        if not allowed:
            return rate_limit_error_response(RateLimitExceededError(retry_after))

        # Reuse this limiter after JWT and database tenant validation.
        request.state.rate_limiter = self.limiter
        return await call_next(request)
