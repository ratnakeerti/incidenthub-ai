"""Test the actual FastAPI middleware, authentication and failure policy."""
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from redis import Redis
from redis.exceptions import ConnectionError

from backend.core.config import get_settings
from backend.core.dependencies import get_unit_of_work
from backend.core.security import create_access_token
from backend.core.user_dependencies import get_user_repository
from backend.main import app
from backend.core.user_dependencies import (
    get_refresh_token_repository, get_session_revocation_cache,
)
from backend.repositories.refresh_token_repository import RefreshTokenRepository
from backend.services.session_revocation_cache import SessionRevocationCache
from backend.models.user import User, UserRole
from backend.repositories.user_repository import UserRepository


@pytest.fixture
def redis_limit_client(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "rate_limit_backend", "redis")
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "rate_limit_window_seconds", 60)
    monkeypatch.setattr(settings, "rate_limit_requests", 50)
    monkeypatch.setattr(settings, "auth_rate_limit_requests", 2)
    monkeypatch.setattr(settings, "rate_limit_user_requests", 2)
    monkeypatch.setattr(settings, "rate_limit_organization_requests", 3)
    # Test double explicitly models a single fixed window.
    counters = {}
    redis = Mock(spec=Redis)

    def evaluate(script, numkeys, key, limit, window):
        count = counters.get(key, 0)
        if count >= limit:
            return [0, window]
        counters[key] = count + 1
        return [1, window]

    redis.eval.side_effect = evaluate
    monkeypatch.setattr("backend.middleware.rate_limit.get_redis_client", lambda: redis)
    monkeypatch.setattr(app, "middleware_stack", None)

    users = {
        101: User(user_id=101, email="a@example.com", full_name="User A", role=UserRole.ENGINEER, organization_id=1),
        102: User(user_id=102, email="b@example.com", full_name="User B", role=UserRole.ENGINEER, organization_id=1),
        201: User(user_id=201, email="c@example.com", full_name="User C", role=UserRole.ENGINEER, organization_id=2),
    }
    repository = Mock(spec=UserRepository)
    repository.get_by_id.side_effect = users.get
    repository.is_organization_active.return_value = True
    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_user_repository] = lambda: repository
    app.dependency_overrides[get_unit_of_work] = lambda: Mock()
    sessions = Mock(spec=RefreshTokenRepository)
    sessions.has_active_session.return_value = True
    revocations = Mock(spec=SessionRevocationCache)
    revocations.is_revoked.return_value = False
    app.dependency_overrides[get_refresh_token_repository] = lambda: sessions
    app.dependency_overrides[get_session_revocation_cache] = lambda: revocations

    try:
        with TestClient(app) as client:
            yield client, redis, counters
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def auth(user_id):
    token = create_access_token(user_id, "11111111-1111-4111-8111-111111111111")
    return {"Authorization": f"Bearer {token}"}


def test_per_user_limit_and_independent_users(redis_limit_client):
    client, redis, counters = redis_limit_client
    for _ in range(2):
        assert client.get("/api/v1/auth/me", headers=auth(101)).status_code == 200
    rejected = client.get("/api/v1/auth/me", headers=auth(101))
    assert rejected.status_code == 429
    assert rejected.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    assert int(rejected.headers["Retry-After"]) > 0
    assert rejected.headers["X-Request-ID"]
    assert rejected.headers["Cache-Control"] == "no-store"
    assert client.get("/api/v1/auth/me", headers=auth(102)).status_code == 200
    assert counters["incidenthub:ratelimit:v1:60:org:1:user:101"] == 2


def test_organization_quota_is_shared_and_tenants_isolated(redis_limit_client):
    client, _, counters = redis_limit_client
    assert client.get("/api/v1/auth/me", headers=auth(101)).status_code == 200
    assert client.get("/api/v1/auth/me", headers=auth(101)).status_code == 200
    assert client.get("/api/v1/auth/me", headers=auth(102)).status_code == 200
    assert client.get("/api/v1/auth/me", headers=auth(102)).status_code == 429
    assert client.get("/api/v1/auth/me", headers=auth(201)).status_code == 200
    assert counters["incidenthub:ratelimit:v1:60:org:1"] == 3
    assert counters["incidenthub:ratelimit:v1:60:org:2"] == 1


def test_invalid_token_only_consumes_ip_quota(redis_limit_client):
    client, redis, counters = redis_limit_client
    response = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid"})
    assert response.status_code == 401
    assert redis.eval.call_count == 1
    assert not any(":org:" in key for key in counters)


@pytest.mark.parametrize("path", ["/api/v1/auth/login", "/api/v1/auth/refresh"])
def test_authentication_endpoints_have_strict_ip_quota(redis_limit_client, path):
    client, _, counters = redis_limit_client
    # Invalid request bodies never access a database, but count as attempts.
    assert client.post(path, json={}).status_code == 422
    assert client.post(path, json={}).status_code == 422
    denied = client.post(path, json={})
    assert denied.status_code == 429
    assert any(":auth:ip:" in key for key in counters)


def test_redis_failure_at_ip_gate_returns_503(redis_limit_client):
    client, redis, _ = redis_limit_client
    redis.eval.side_effect = ConnectionError("offline")
    response = client.get("/api/v1/auth/me", headers=auth(101))
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "RATE_LIMIT_UNAVAILABLE"
    assert response.headers["Retry-After"] == "1"
    assert response.headers["Cache-Control"] == "no-store"
    assert client.get("/health").status_code == 200


def test_redis_failure_after_authenticated_gate_returns_503(redis_limit_client):
    client, redis, _ = redis_limit_client
    redis.eval.side_effect = [[1, 60], ConnectionError("offline")]
    response = client.get("/api/v1/auth/me", headers=auth(101))
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "RATE_LIMIT_UNAVAILABLE"
    assert response.headers["Retry-After"] == "1"


def test_options_and_health_bypass_counters(redis_limit_client):
    client, redis, _ = redis_limit_client
    assert client.get("/health").status_code == 200
    response = client.options(
        "/api/v1/auth/me",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert response.status_code == 200
    redis.eval.assert_not_called()


def test_general_ip_limit_applies_before_auth(redis_limit_client, monkeypatch):
    client, redis, _ = redis_limit_client
    monkeypatch.setattr(get_settings(), "rate_limit_requests", 1)
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me", headers=auth(101)).status_code == 429
    assert redis.eval.call_count == 2


def test_authenticated_dependency_counts_only_once_per_incident_request(
    redis_limit_client, repository, cache_service, monkeypatch
):
    from backend.core.dependencies import get_repository, get_cache_service
    from backend.core.auth import get_current_user

    client, redis, _ = redis_limit_client
    # Do not override get_current_user: exercise real auth + RBAC + rate limit.
    assert get_current_user not in app.dependency_overrides
    monkeypatch.setitem(app.dependency_overrides, get_repository, lambda: repository)
    monkeypatch.setitem(app.dependency_overrides, get_cache_service, lambda: cache_service)
    response = client.get("/api/v1/incidents", headers=auth(101))
    assert response.status_code == 200
    # General IP, user and organization, exactly once each.
    assert redis.eval.call_count == 3


def test_disabled_limits_do_not_call_redis(redis_limit_client, monkeypatch):
    client, redis, _ = redis_limit_client
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", False)
    assert client.get("/api/v1/auth/me", headers=auth(101)).status_code == 200
    redis.eval.assert_not_called()


def test_inactive_organization_never_consumes_authenticated_quota(redis_limit_client, monkeypatch):
    client, redis, counters = redis_limit_client
    repository = app.dependency_overrides[get_user_repository]()
    repository.is_organization_active.return_value = False
    response = client.get("/api/v1/auth/me", headers=auth(101))
    assert response.status_code == 401
    assert redis.eval.call_count == 1
    assert not any(":org:" in key for key in counters)


def test_open_rate_limit_circuit_still_fails_closed(redis_limit_client):
    client, redis, _ = redis_limit_client
    redis.eval.side_effect = ConnectionError("offline")
    attempts = get_settings().redis_breaker_failure_threshold
    for _ in range(attempts + 2):
        response = client.get("/api/v1/auth/me", headers=auth(101))
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "RATE_LIMIT_UNAVAILABLE"
    assert redis.eval.call_count == attempts
    assert client.get("/health").status_code == 200
