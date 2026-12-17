
import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from backend.core.exceptions import (
    ApplicationError,
    ConcurrentUpdateError,
    IncidentNotFoundError,
    DuplicateIncidentError
)

logger = logging.getLogger(__name__)

ERROR_STATUS_MAP = {
    IncidentNotFoundError: 404,
    DuplicateIncidentError: 409,
    ConcurrentUpdateError: 409
}

def register_exception_handlers(app: FastAPI):

    @app.exception_handler(ApplicationError)
    async def application_error_handler(
        request: Request,
        exc: ApplicationError
    ):
        status_code = ERROR_STATUS_MAP.get(
            type(exc), 500
        )

        if status_code == 500:
            logger.error(
                "Unhandled application error",
                exc_info=exc
            )

        return JSONResponse(
            status_code=status_code,
            content={
                "success": False,
                "error": {
                    "code": exc.error_code,
                    "message": (
                        exc.message if status_code < 500
                        else "Internal server error"
                    )
                }
            }
        )