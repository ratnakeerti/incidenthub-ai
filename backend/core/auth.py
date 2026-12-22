
from typing import Annotated

import jwt

from fastapi import Depends

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from backend.models.user import User

from backend.core.security import decode_access_token

from backend.core.exceptions import AuthenticationRequiredError

from backend.core.user_dependencies import (
    get_user_repository,
    get_unit_of_work
)

from backend.repositories.user_repository import UserRepository

from backend.db.unit_of_work import UnitOfWork


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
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
    ]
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

        if not 1 <= user_id <= 2**63 - 1:
            raise AuthenticationRequiredError()

    except (jwt.InvalidTokenError, ValueError, KeyError, TypeError):

        raise AuthenticationRequiredError() from None

    # Step 3: Retrieve and validate user
    try:

        user = repository.get_by_id(user_id)

        if user is None or not user.is_active:

            raise AuthenticationRequiredError()

        # Step 4: Validate organization
        if not repository.is_organization_active(
            user.organization_id
        ):

            raise AuthenticationRequiredError()

        return user

    finally:

        unit_of_work.rollback()


CurrentUserDep = Annotated[
    User,
    Depends(get_current_user)
]
