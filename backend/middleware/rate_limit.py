
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from backend.core.config import get_settings

from backend.core.rate_limiter import (
    FixedWindowRateLimiter
)


class RateLimitMiddleware(BaseHTTPMiddleware):

    def __init__(self, app):

        super().__init__(app)

        self.settings = get_settings()

        self.limiter = FixedWindowRateLimiter(
            self.settings.rate_limit_window_seconds
        )

    async def dispatch(self, request, call_next):

        if not self.settings.rate_limit_enabled:

            return await call_next(request)

        path = request.url.path.rstrip("/")

        if (
            request.method == "OPTIONS"
            or not path.startswith("/api/")
        ):

            return await call_next(request)

        client_ip = (
            request.client.host
            if request.client
            else "unknown"
        )

        limit = self.settings.rate_limit_requests

        key = f"api:{client_ip}"

        allowed, retry_after = self.limiter.allow(
            key,
            limit
        )

        if allowed and path in {
            "/api/v1/auth/login",
            "/api/v1/auth/refresh"
        }:

            allowed, retry_after = self.limiter.allow(
                f"auth:{client_ip}",
                self.settings.auth_rate_limit_requests
            )

        if not allowed:

            return JSONResponse(
                status_code=429,
                content={
                    "success": False,
                    "error": {
                        "code": "RATE_LIMIT_EXCEEDED",
                        "message": "Too many requests"
                    }
                },
                headers={
                    "Retry-After": str(retry_after)
                }
            )

        return await call_next(request)
