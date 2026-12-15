
from unittest.mock import Mock

from fastapi.testclient import TestClient

from backend.main import app
from backend.core.dependencies import get_repository
from backend.repositories.incident_repository import (
    InMemoryIncidentRepository
)

def test_get_incident_not_found():

    repository = InMemoryIncidentRepository()

    app.dependency_overrides[get_repository] = (
        lambda: repository
    )

    try:
        with TestClient(app) as client:
            response = client.get("/api/v1/incidents/999")

        assert response.status_code == 404

        assert response.json()["error"]["code"] == (
            "INCIDENT_NOT_FOUND"
        )

    finally:
        app.dependency_overrides.pop(
            get_repository, None
        )

def test_health_check():

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}