from collections.abc import Callable
from backend.models.user import User
from backend.models.permission import Permission
from backend.core.auth import CurrentUserDep

from backend.core.permissions import has_permission
from backend.core.exceptions import PermissionDeniedError
from backend.core.audit import audit_event

def require_permission(
    permission: Permission
) -> Callable[..., User]:

    def authorize(
        current_user: CurrentUserDep
    ) -> User:

        if not has_permission(
            current_user.role,
            permission
        ):

            audit_event(
                event="permission_denied",
                user_id=current_user.user_id,
                organization_id=current_user.organization_id
            )
            raise PermissionDeniedError()

        return current_user

    return authorize