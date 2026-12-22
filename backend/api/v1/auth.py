
from fastapi import APIRouter

from backend.core.dependencies import UserServiceDep

from backend.db.models import user
from backend.schemas.user import (
    UserCreate,
    UserResponse
)
from fastapi import Response

from backend.schemas.user import (
    UserLogin,
    TokenResponse
)
from backend.core.auth import CurrentUserDep
from backend.core.dependencies import SessionServiceDep
from backend.schemas.user import RefreshTokenRequest

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=201
)
def register(
    data: UserCreate,
    service: UserServiceDep
):

    user = service.register(
        email=str(data.email),
        full_name=data.full_name,
        password=data.password.get_secret_value()
    )

    return UserResponse(
        id=user.user_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        organization_id=user.organization_id
    )


@router.post(
    "/login",
    response_model=TokenResponse
)
def login(
    data: UserLogin,
    service: UserServiceDep,
    response: Response
):

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"

    return service.login(
        email=str(data.email),
        password=data.password.get_secret_value()
    )


@router.get(
    "/me",
    response_model=UserResponse
)
def get_current_user_profile(
    current_user: CurrentUserDep
):
    return UserResponse(
        id=current_user.user_id,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
        is_active=current_user.is_active,
        organization_id=current_user.organization_id
    )



@router.post(
    "/refresh",
    response_model=TokenResponse
)
def refresh_access_token(
    data: RefreshTokenRequest,
    service: SessionServiceDep,
    response: Response
):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return service.refresh(
        data.refresh_token.get_secret_value()
    )


@router.post(
    "/logout",
    status_code=204
)
def logout(
    data: RefreshTokenRequest,
    service: SessionServiceDep
):
    service.logout(
        data.refresh_token.get_secret_value()
    )
    return Response(status_code=204)
