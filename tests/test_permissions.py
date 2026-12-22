
import pytest

from backend.models.user import UserRole
from backend.models.permission import Permission
from backend.core.permissions import has_permission


@pytest.mark.parametrize("permission", list(Permission))
def test_admin_permissions(permission):

    assert has_permission(
        UserRole.ADMIN,
        permission
    )


@pytest.mark.parametrize(
    "permission, expected",
    [
        (Permission.INCIDENT_READ, True),
        (Permission.INCIDENT_CREATE, True),
        (Permission.INCIDENT_UPDATE, True),
        (Permission.INCIDENT_DELETE, False),
        (Permission.INCIDENT_ANALYZE, True),
        (Permission.USER_MANAGE, False)
    ]
)
def test_engineer_permissions(permission, expected):

    assert has_permission(
        UserRole.ENGINEER,
        permission
    ) == expected


@pytest.mark.parametrize("permission", list(Permission))
def test_viewer_permissions(permission):

    assert has_permission(
        UserRole.VIEWER,
        permission
    ) == (permission == Permission.INCIDENT_READ)


def test_unknown_role():

    assert not has_permission(
        "UNKNOWN",
        Permission.INCIDENT_READ
    )
