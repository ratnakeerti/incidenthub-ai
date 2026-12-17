
import logging

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from backend.db.session import get_db


logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check():
    return {"status": "healthy"}


@router.get("/health/ready")
def readiness_check(
    db: Annotated[Session, Depends(get_db)]
):

    try:
        db.execute(text("SELECT 1"))

        return {
            "status": "ready",
            "database": "connected"
        }

    except SQLAlchemyError:

        logger.exception(
            "Database connectivity check failed"
        )

        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "database": "unavailable"
            }
        )
