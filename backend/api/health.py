import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.core.config import Settings, get_settings
from backend.core.redis_client import get_redis_client
from backend.db.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check():
    # Liveness: deliberately independent of external dependencies.
    return {"status": "healthy"}


@router.get("/health/ready")
def readiness_check(
    db: Annotated[Session, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    redis_required = (
        settings.rate_limit_enabled and settings.rate_limit_backend == "redis"
    )

    def response(status: str, database: str, redis: str, code: int):
        return JSONResponse(
            status_code=code,
            content={
                "status": status,
                "database": database,
                "redis": redis,
                "redis_required": redis_required,
            },
            headers={"Cache-Control": "no-store"},
        )

    try:
        db.execute(text("SELECT 1"))
        # Release the DB transaction before contacting Redis.
        db.rollback()
    except SQLAlchemyError:
        logger.warning("Database readiness check failed")
        return response("not_ready", "unavailable", "not_checked", 503)

    try:
        # Direct probe, deliberately independent of application circuit state.
        redis_ok = bool(redis_client.ping())
    except RedisError:
        redis_ok = False

    if redis_ok:
        return response("ready", "connected", "connected", 200)

    if redis_required:
        return response("not_ready", "connected", "unavailable", 503)

    return response("degraded", "connected", "unavailable", 200)
