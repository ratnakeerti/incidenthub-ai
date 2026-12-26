
import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder

from backend.core.exceptions import (
    ApplicationError,
    IncidentNotFoundError,
    DuplicateIncidentError,
    ConcurrentUpdateError,
    DuplicateUserError,
    InvalidCredentialsError,
    AuthenticationRequiredError,
    InvalidRefreshTokenError,
    PermissionDeniedError,
    RateLimitExceededError,
    RateLimitUnavailableError,
)


logger = logging.getLogger(__name__)


ERROR_STATUS_MAP = {
    IncidentNotFoundError: 404,
    DuplicateIncidentError: 409,
    ConcurrentUpdateError: 409,
    DuplicateUserError: 409,
    InvalidCredentialsError: 401,
    AuthenticationRequiredError: 401,
    InvalidRefreshTokenError: 401,
    PermissionDeniedError: 403
}


def rate_limit_error_response(
    exc: RateLimitExceededError | RateLimitUnavailableError,
) -> JSONResponse:
    """Same response shape for middleware and authenticated dependencies."""
    status = 429 if isinstance(exc, RateLimitExceededError) else 503
    return JSONResponse(
        status_code=status,
        content={
            "success": False,
            "error": {"code": exc.error_code, "message": exc.message},
        },
        headers={"Retry-After": str(exc.retry_after)},
    )


def register_exception_handlers(app: FastAPI):

    @app.exception_handler(ApplicationError)
    async def application_error_handler(
        request: Request,
        exc: ApplicationError
    ):

        if isinstance(exc, (RateLimitExceededError, RateLimitUnavailableError)):
            return rate_limit_error_response(exc)

        status_code = ERROR_STATUS_MAP.get(
            type(exc),
            500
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
                        exc.message
                        if status_code < 500
                        else "Internal server error"
                    )
                }
            },
            headers=(
                {"WWW-Authenticate": "Bearer"}
                if status_code == 401
                else None
            )
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request,
        exc: RequestValidationError
    ):

        errors = [
            {
                "loc": error["loc"],
                "msg": error["msg"],
                "type": error["type"]
            }
            for error in exc.errors()
        ]

        return JSONResponse(
            status_code=422,
            content={
                "detail": jsonable_encoder(errors)
            }
        )
