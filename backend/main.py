
from fastapi import FastAPI

from backend.api.health import router as health_router
from backend.api.v1.router import api_router
from backend.core.exception_handlers import (
    register_exception_handlers
)
from fastapi.middleware.cors import CORSMiddleware
from backend.core.config import get_settings
import logging
from backend.middleware.security import (
    SecurityHeadersMiddleware
)
from backend.middleware.rate_limit import (
    RateLimitMiddleware
)
from backend.middleware.request_logging import (
    RequestLoggingMiddleware
)
from backend.api.v1.background_jobs import (
    router as background_jobs_router,
)
from backend.api.v1.redis_jobs import (
    router as redis_jobs_router,
)
from backend.api.v1.persistent_jobs import (
    router as persistent_jobs_router,
)
from prometheus_client import make_asgi_app

app = FastAPI(
    title="IncidentHub AI",
    description="AI-powered multi-tenant incident management platform",
    version="0.4.0"
)
metrics_app = make_asgi_app()

app.mount(
    "/metrics",
    metrics_app,
)

register_exception_handlers(app)
app.include_router(
    background_jobs_router,
    prefix="/api/v1",
)
app.include_router(
    redis_jobs_router,
    prefix="/api/v1",
)
app.include_router(
    persistent_jobs_router,
    prefix="/api/v1",
)

app.include_router(health_router)

app.include_router(api_router)
settings = get_settings()
app.add_middleware(RateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestLoggingMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_credentials=False,
    allow_methods=[
        "GET",
        "POST",
        "PATCH",
        "DELETE",
        "OPTIONS"
    ],
    allow_headers=[
        "Authorization",
        "Content-Type"
    ],
    expose_headers=[
        "X-Request-ID",
        "Retry-After"
    ]
)

@app.get("/")
def root():

    return {
        "message": "Welcome to IncidentHub AI"
    }
