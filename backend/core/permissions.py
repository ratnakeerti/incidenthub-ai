
from backend.models.user import UserRole
from backend.models.permission import Permission


ROLE_PERMISSIONS = {
    UserRole.ADMIN: frozenset(Permission),

    UserRole.ENGINEER: frozenset({
        Permission.INCIDENT_READ,
        Permission.INCIDENT_CREATE,
        Permission.INCIDENT_UPDATE,
        Permission.INCIDENT_ANALYZE
    }),

    UserRole.VIEWER: frozenset({
        Permission.INCIDENT_READ
    })
}


def has_permission(
    role: UserRole,
    permission: Permission
) -> bool:

    return permission in ROLE_PERMISSIONS.get(
        role,
        frozenset()
    )
