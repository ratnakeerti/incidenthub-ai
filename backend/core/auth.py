
from datetime import datetime, timezone
from typing import Annotated

import logging

import jwt
from redis.exceptions import RedisError
from backend.core.redis_resilience import CircuitOpenError

from fastapi import Depends, Request

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from backend.models.user import User

from backend.core.security import decode_access_token

from backend.core.config import get_settings
from backend.core.exceptions import (
    AuthenticationRequiredError,
    RateLimitExceededError,
    RateLimitUnavailableError,
)

from backend.core.user_dependencies import (
    get_user_repository,
    get_unit_of_work,
    get_refresh_token_repository,
    get_session_revocation_cache
)

from backend.repositories.user_repository import UserRepository
from backend.repositories.refresh_token_repository import RefreshTokenRepository
from backend.services.session_revocation_cache import SessionRevocationCache

from backend.db.unit_of_work import UnitOfWork


bearer_scheme = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)


def _enforce_authenticated_limits(
    request: Request,
    organization_id: int,
    user_id: int,
) -> None:
    # The middleware attaches its limiter only for enabled API requests
    # that passed the initial IP gate. IDs come from verified authentication.
    limiter = getattr(request.state, "rate_limiter", None)
    if limiter is None:
        return

    settings = get_settings()
    try:
        allowed, retry_after = limiter.allow(
            f"org:{organization_id}:user:{user_id}",
            settings.rate_limit_user_requests,
        )
        if allowed:
            allowed, retry_after = limiter.allow(
                f"org:{organization_id}",
                settings.rate_limit_organization_requests,
            )
    except RedisError as exc:
        if isinstance(exc, CircuitOpenError):
            logger.debug("Authenticated rate limiter circuit open")
        else:
            logger.warning("Authenticated rate limiter unavailable")
        raise RateLimitUnavailableError() from exc

    if not allowed:
        raise RateLimitExceededError(retry_after)


def get_current_user(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme)
    ],
    repository: Annotated[
        UserRepository,
        Depends(get_user_repository)
    ],
    unit_of_work: Annotated[
        UnitOfWork,
        Depends(get_unit_of_work)
    ],
    refresh_repository: Annotated[
        RefreshTokenRepository,
        Depends(get_refresh_token_repository)
    ],
    revocation_cache: Annotated[
        SessionRevocationCache,
        Depends(get_session_revocation_cache)
    ],
) -> User:

    # Step 1: Validate credentials
    if credentials is None:
        raise AuthenticationRequiredError()

    # Step 2: Decode JWT and extract user ID
    try:

        payload = decode_access_token(
            credentials.credentials
        )

        user_id = int(payload["sub"])
        session_id = payload["sid"]

        if not 1 <= user_id <= 2**63 - 1:
            raise AuthenticationRequiredError()

    except (jwt.InvalidTokenError, ValueError, KeyError, TypeError):

        raise AuthenticationRequiredError() from None

    # A hit can reject immediately. A miss/error is never authorization.
    # No database transaction is held while looking up the Redis marker.
    if revocation_cache.is_revoked(user_id, session_id):
        raise AuthenticationRequiredError()

    # Step 3: Validate the session and user against the primary database.
    try:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        if not refresh_repository.has_active_session(user_id, session_id, now):
            raise AuthenticationRequiredError()

        user = repository.get_by_id(user_id)

        if user is None or not user.is_active:

            raise AuthenticationRequiredError()

        # Step 4: Validate organization
        if not repository.is_organization_active(
            user.organization_id
        ):

            raise AuthenticationRequiredError()

    finally:
        unit_of_work.rollback()

    # Release the authentication database transaction before Redis I/O.
    _enforce_authenticated_limits(
        request,
        organization_id=user.organization_id,
        user_id=user_id,
    )
    return user


CurrentUserDep = Annotated[
    User,
    Depends(get_current_user)
]
