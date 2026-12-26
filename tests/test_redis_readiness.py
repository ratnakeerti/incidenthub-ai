from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from redis import Redis
from redis.exceptions import ConnectionError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.core.config import get_settings
from backend.core.redis_client import get_redis_client
from backend.db.session import get_db
from backend.main import app


@pytest.fixture
def health_client(monkeypatch):
    db = Mock(spec=Session)
    redis = Mock(spec=Redis)
    redis.ping.return_value = True
    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_redis_client] = lambda: redis
    try:
        with TestClient(app) as client:
            yield client, db, redis
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def test_liveness_does_not_contact_dependencies(health_client):
    client, db, redis = health_client
    assert client.get("/health").json() == {"status": "healthy"}
    db.execute.assert_not_called()
    redis.ping.assert_not_called()


def test_ready_when_dependencies_connected(health_client):
    client, db, redis = health_client

    def ping():
        db.rollback.assert_called_once()
        return True

    redis.ping.side_effect = ping
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ready", "database": "connected",
        "redis": "connected", "redis_required": False,
    }
    assert response.headers["cache-control"] == "no-store"
    db.execute.assert_called_once()
    redis.ping.assert_called_once()


@pytest.mark.parametrize("enabled,backend,expected", [
    (True, "memory", 200),
    (False, "redis", 200),
    (True, "redis", 503),
])
def test_redis_unavailable_readiness_policy(health_client, monkeypatch, enabled, backend, expected):
    client, db, redis = health_client
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", enabled)
    monkeypatch.setattr(get_settings(), "rate_limit_backend", backend)
    redis.ping.side_effect = ConnectionError("offline")
    response = client.get("/health/ready")
    assert response.status_code == expected
    data = response.json()
    assert data["status"] == ("not_ready" if expected == 503 else "degraded")
    assert data["database"] == "connected"
    assert data["redis"] == "unavailable"
    assert data["redis_required"] == (expected == 503)


def test_database_unavailable_is_not_ready(health_client):
    client, db, redis = health_client
    db.execute.side_effect = SQLAlchemyError("database offline")
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["database"] == "unavailable"
    assert response.json()["redis"] == "not_checked"
    redis.ping.assert_not_called()
