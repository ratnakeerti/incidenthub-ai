
from unittest.mock import Mock

import pytest

from fastapi.testclient import TestClient

from backend.main import app
from backend.core.user_dependencies import (
    get_refresh_token_repository, get_session_revocation_cache,
)
from backend.repositories.refresh_token_repository import RefreshTokenRepository
from backend.services.session_revocation_cache import SessionRevocationCache

from backend.models.user import User, UserRole

from backend.core.security import create_access_token

from backend.core.dependencies import (
    get_user_repository,
    get_unit_of_work
)

from backend.repositories.user_repository import (
    UserRepository
)

from backend.db.unit_of_work import UnitOfWork


@pytest.fixture
def auth_client():

    repository = Mock(spec=UserRepository)

    unit_of_work = Mock(spec=UnitOfWork)
    repository.is_organization_active.return_value = True
    
    repository.get_by_id.return_value = User(
        user_id=101,
        email="engineer@example.com",
        full_name="Test Engineer",
        role=UserRole.ENGINEER,
        is_active=True
    )

    previous_overrides = (
        app.dependency_overrides.copy()
    )

    app.dependency_overrides[
        get_user_repository
    ] = lambda: repository

    app.dependency_overrides[
        get_unit_of_work
    ] = lambda: unit_of_work

    sessions = Mock(spec=RefreshTokenRepository)
    sessions.has_active_session.return_value = True
    revocations = Mock(spec=SessionRevocationCache)
    revocations.is_revoked.return_value = False
    app.dependency_overrides[get_refresh_token_repository] = lambda: sessions
    app.dependency_overrides[get_session_revocation_cache] = lambda: revocations

    try:

        with TestClient(app) as client:

            yield client, repository

    finally:

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            previous_overrides
        )


def test_authenticated_user(auth_client):

    client, repository = auth_client

    token = create_access_token(101, "11111111-1111-4111-8111-111111111111")

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 200

    assert response.json()["id"] == 101

    assert response.json()["role"] == "ENGINEER"

    repository.get_by_id.assert_called_once_with(101)


def test_missing_token(auth_client):

    client, _ = auth_client

    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401

    assert response.headers[
        "WWW-Authenticate"
    ] == "Bearer"


def test_invalid_token(auth_client):

    client, _ = auth_client

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": "Bearer invalid-token"
        }
    )

    assert response.status_code == 401


def test_inactive_user(auth_client):

    client, repository = auth_client

    repository.get_by_id.return_value.is_active = False

    token = create_access_token(101, "11111111-1111-4111-8111-111111111111")

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 401


def test_deleted_user(auth_client):

    client, repository = auth_client

    repository.get_by_id.return_value = None

    token = create_access_token(101, "11111111-1111-4111-8111-111111111111")

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 401


def test_incidents_require_authentication(auth_client):

    client, _ = auth_client

    response = client.get("/api/v1/incidents")

    assert response.status_code == 401


def test_analysis_requires_authentication(auth_client):

    client, _ = auth_client

    response = client.post(
        "/api/v1/analysis/incidents"
    )

    assert response.status_code == 401
