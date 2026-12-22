
import pytest

from backend.main import app

from backend.core.auth import get_current_user

from backend.models.user import User, UserRole

@pytest.fixture
def role_client(client):

    def configure_role(role: UserRole):

        app.dependency_overrides[
            get_current_user
        ] = lambda: User(
            user_id=101,
            email="test@example.com",
            full_name="Test User",
            role=role,
            is_active=True
        )

        return client

    return configure_role

@pytest.mark.parametrize("role", list(UserRole))
def test_read_incidents(role_client, role):

    client = role_client(role)

    response = client.get("/api/v1/incidents")

    assert response.status_code == 200

@pytest.mark.parametrize(
    "role, expected",
    [
        (UserRole.ADMIN, 201),
        (UserRole.ENGINEER, 201),
        (UserRole.VIEWER, 403)
    ]
)
def test_create_incident(
    role_client,
    role,
    expected
):

    client = role_client(role)

    response = client.post(
        "/api/v1/incidents",
        json={
            "incident_id": 1,
            "title": "Database outage",
            "severity": "P1"
        }
    )

    assert response.status_code == expected

def test_engineer_cannot_delete(role_client):

    client = role_client(UserRole.ENGINEER)

    response = client.delete(
        "/api/v1/incidents/1"
    )

    assert response.status_code == 403

def test_viewer_cannot_update(role_client):

    client = role_client(UserRole.VIEWER)

    response = client.patch(
        "/api/v1/incidents/1",
        json={"severity": "P2"}
    )

    assert response.status_code == 403

def test_viewer_cannot_analyze(role_client):

    client = role_client(UserRole.VIEWER)

    response = client.post(
        "/api/v1/incidents/1/analyze"
    )

    assert response.status_code == 403

def test_admin_can_delete(role_client):

    client = role_client(UserRole.ADMIN)

    response = client.post(
        "/api/v1/incidents",
        json={
            "incident_id": 1,
            "title": "Database outage",
            "severity": "P1"
        }
    )

    assert response.status_code == 201

    response = client.delete(
        "/api/v1/incidents/1"
    )

    assert response.status_code == 204