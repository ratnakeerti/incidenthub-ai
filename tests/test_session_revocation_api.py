"""Exercise auth endpoints, real SQLAlchemy session queries, and Redis cache.

SQLite is only a lightweight test store; it does not validate MySQL locking.
Redis is emulated, and each request uses a fresh database session.
"""
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest
from fakeredis import FakeRedis
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError
from sqlalchemy import create_engine, update
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.core.cache_keys import CacheKeys
from backend.core.security import decode_access_token, hash_password
from backend.core.user_dependencies import get_session_revocation_cache, get_user_repository
from backend.db.models.refresh_token import RefreshTokenModel
from backend.db.session import get_db
from backend.main import app
from backend.models.user import User, UserRole
from backend.models.user_credentials import UserCredentials
from backend.repositories.refresh_token_repository import RefreshTokenRepository
from backend.repositories.user_repository import UserRepository
from backend.services.session_revocation_cache import SessionRevocationCache


@pytest.fixture
def session_api():
    # SQLite needs INTEGER PRIMARY KEY (the MySQL model uses BIGINT).
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as conn:
        conn.exec_driver_sql("""
            CREATE TABLE refresh_tokens (
                id INTEGER PRIMARY KEY,
                user_id BIGINT NOT NULL,
                token_hash VARCHAR(64) NOT NULL UNIQUE,
                family_id VARCHAR(36) NOT NULL,
                expires_at DATETIME NOT NULL,
                revoked_at DATETIME,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

    user = User(
        user_id=101, email="engineer@example.com", full_name="Engineer",
        role=UserRole.ENGINEER, organization_id=1,
    )
    users = Mock(spec=UserRepository)
    users.get_by_id.side_effect = lambda user_id: user if user_id == 101 else None
    users.is_organization_active.return_value = True
    users.get_credentials_by_email.return_value = UserCredentials(
        user=user, password_hash=hash_password("ExamplePassword@123")
    )
    redis = FakeRedis(decode_responses=True)

    def db_override():
        with Session(engine, expire_on_commit=False) as db:
            yield db

    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = db_override
    app.dependency_overrides[get_user_repository] = lambda: users
    app.dependency_overrides[get_session_revocation_cache] = lambda: SessionRevocationCache(redis)
    try:
        with TestClient(app) as client:
            yield client, redis, engine
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        engine.dispose()


def login(client):
    response = client.post("/api/v1/auth/login", json={
        "email": "engineer@example.com",
        "password": "ExamplePassword@123",
    })
    assert response.status_code == 200, response.text
    return response.json()


def refresh(client, tokens):
    return client.post("/api/v1/auth/refresh", json={
        "refresh_token": tokens["refresh_token"]
    })


def logout(client, tokens):
    return client.post("/api/v1/auth/logout", json={
        "refresh_token": tokens["refresh_token"]
    })


def me(client, tokens):
    return client.get("/api/v1/auth/me", headers={
        "Authorization": f"Bearer {tokens['access_token']}"
    })


def key_for(tokens):
    payload = decode_access_token(tokens["access_token"])
    return CacheKeys.revoked_session(int(payload["sub"]), payload["sid"])


def test_logout_revokes_all_access_tokens_in_one_family_only(session_api, monkeypatch):
    client, redis, _ = session_api
    first = login(client)
    other = login(client)
    response = refresh(client, first)
    assert response.status_code == 200
    rotated = response.json()

    a = decode_access_token(first["access_token"])
    b = decode_access_token(rotated["access_token"])
    assert a["sid"] == b["sid"]
    assert a["jti"] != b["jti"]
    assert a["sid"] != decode_access_token(other["access_token"])["sid"]
    assert me(client, first).status_code == 200
    assert me(client, rotated).status_code == 200

    assert logout(client, rotated).status_code == 204
    key = key_for(first)
    assert redis.get(key) == "1"
    assert redis.ttl(key) > 0

    # A cache hit must reject without doing the session SQL query.
    with monkeypatch.context() as patch:
        lookup = Mock(side_effect=AssertionError("Unexpected database lookup"))
        patch.setattr(RefreshTokenRepository, "has_active_session", lookup)
        assert me(client, first).status_code == 401
        assert me(client, rotated).status_code == 401
        lookup.assert_not_called()

    assert me(client, other).status_code == 200
    # Simulate Redis eviction/restart: the durable revocation remains effective.
    redis.delete(key)
    assert me(client, rotated).status_code == 401
    assert me(client, other).status_code == 200


def test_refresh_reuse_revokes_entire_session(session_api):
    client, redis, _ = session_api
    first = login(client)
    rotated = refresh(client, first).json()
    assert me(client, rotated).status_code == 200
    assert refresh(client, first).status_code == 401
    assert redis.get(key_for(rotated)) == "1"
    assert me(client, first).status_code == 401
    assert me(client, rotated).status_code == 401
    assert refresh(client, rotated).status_code == 401


def test_redis_outage_never_restores_revoked_access(session_api, monkeypatch):
    client, redis, _ = session_api
    revoked = login(client)
    active = login(client)
    monkeypatch.setattr(redis, "exists", Mock(side_effect=ConnectionError("offline")))
    monkeypatch.setattr(redis, "set", Mock(side_effect=ConnectionError("offline")))
    assert me(client, active).status_code == 200
    assert logout(client, revoked).status_code == 204
    assert me(client, revoked).status_code == 401
    assert me(client, active).status_code == 200


def test_expired_session_denied_even_when_jwt_valid(session_api):
    client, _, engine = session_api
    tokens = login(client)
    sid = decode_access_token(tokens["access_token"])["sid"]
    with engine.begin() as conn:
        conn.execute(update(RefreshTokenModel).where(
            RefreshTokenModel.family_id == sid
        ).values(expires_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=1)))
    assert me(client, tokens).status_code == 401


def test_session_must_belong_to_authenticated_user(session_api):
    client, _, engine = session_api
    tokens = login(client)
    sid = decode_access_token(tokens["access_token"])["sid"]
    with engine.begin() as conn:
        conn.execute(update(RefreshTokenModel).where(
            RefreshTokenModel.family_id == sid
        ).values(user_id=102))
    assert me(client, tokens).status_code == 401


def test_unknown_logout_is_idempotent(session_api):
    client, _, _ = session_api
    assert logout(client, {"refresh_token": "x" * 64}).status_code == 204


def test_open_session_circuit_never_bypasses_authoritative_revocation(session_api, monkeypatch):
    from backend.core.redis_resilience import RedisCircuitBreaker, ResilientRedis

    client, redis, _ = session_api
    revoked = login(client)
    active = login(client)
    breaker = RedisCircuitBreaker("session_revocation", 1, 10)
    cache = SessionRevocationCache(ResilientRedis(redis, breaker))
    monkeypatch.setitem(app.dependency_overrides, get_session_revocation_cache, lambda: cache)
    lookup = Mock(side_effect=ConnectionError("offline"))
    publish = Mock(side_effect=ConnectionError("offline"))
    monkeypatch.setattr(redis, "exists", lookup)
    monkeypatch.setattr(redis, "set", publish)

    assert me(client, active).status_code == 200
    assert breaker.snapshot().state == "open"
    assert logout(client, revoked).status_code == 204
    assert me(client, revoked).status_code == 401
    assert me(client, active).status_code == 200
    lookup.assert_called_once()
    publish.assert_not_called()
