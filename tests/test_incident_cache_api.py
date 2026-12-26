import json
from unittest.mock import Mock, call

from redis.exceptions import ConnectionError

from backend.core.auth import get_current_user
from backend.core.cache_keys import CacheKeys
from backend.main import app
from backend.models.user import User, UserRole

BASE_URL = "/api/v1/incidents"
INCIDENT = {
    "incident_id": 101,
    "title": "Database failure",
    "severity": "P1",
}
KEY = CacheKeys.incident(1, 101)


def create_incident(client):
    response = client.post(BASE_URL, json=INCIDENT)
    assert response.status_code == 201
    return response.json()


def test_cache_miss_then_hit(client, repository, cache_redis, monkeypatch):
    expected = create_incident(client)
    loader = Mock(wraps=repository.get_by_id)
    monkeypatch.setattr(repository, "get_by_id", loader)

    first = client.get(f"{BASE_URL}/101")
    second = client.get(f"{BASE_URL}/101")

    assert first.status_code == second.status_code == 200
    assert first.json() == second.json() == expected
    loader.assert_called_once_with(101)
    assert cache_redis.get.call_count == 2
    cache_redis.set.assert_called_once()
    key, payload = cache_redis.set.call_args.args
    assert key == KEY
    assert json.loads(payload) == expected
    assert cache_redis.set.call_args.kwargs == {"ex": 300}


def test_update_invalidates_cached_incident(client, cache_redis):
    create_incident(client)
    assert client.get(f"{BASE_URL}/101").json()["status"] == "OPEN"

    updated = client.patch(f"{BASE_URL}/101", json={"status": "RESOLVED"})
    assert updated.status_code == 200
    assert cache_redis.delete.call_args_list == [call(KEY), call(KEY)]
    fresh = client.get(f"{BASE_URL}/101")
    assert fresh.status_code == 200
    assert fresh.json()["status"] == "RESOLVED"
    assert cache_redis.set.call_count == 2


def test_delete_invalidates_cached_incident(client, cache_redis):
    create_incident(client)
    assert client.get(f"{BASE_URL}/101").status_code == 200
    assert client.delete(f"{BASE_URL}/101").status_code == 204

    assert cache_redis.delete.call_args_list == [call(KEY), call(KEY)]
    response = client.get(f"{BASE_URL}/101")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "INCIDENT_NOT_FOUND"
    assert cache_redis.set.call_count == 1


def test_redis_unavailable_falls_back(client, cache_redis):
    expected = create_incident(client)
    cache_redis.get.side_effect = ConnectionError("Redis unavailable")
    cache_redis.set.side_effect = ConnectionError("Redis unavailable")

    response = client.get(f"{BASE_URL}/101")

    assert response.status_code == 200
    assert response.json() == expected


def test_invalid_cached_response_reloads(client, cache_redis):
    expected = create_incident(client)
    cache_redis.set(KEY, json.dumps({"id": 101}), ex=300)
    cache_redis.reset_mock()

    response = client.get(f"{BASE_URL}/101")

    assert response.status_code == 200
    assert response.json() == expected
    cache_redis.delete.assert_called_once_with(KEY)
    cache_redis.set.assert_called_once()


def test_mismatched_cached_id_reloads(client, cache_redis):
    expected = create_incident(client)
    cache_redis.set(KEY, json.dumps({**expected, "id": 999}), ex=300)
    cache_redis.reset_mock()

    response = client.get(f"{BASE_URL}/101")

    assert response.status_code == 200
    assert response.json() == expected
    cache_redis.delete.assert_called_once_with(KEY)


def test_tenant_mismatch_does_not_read_cache(client, cache_redis, repository):
    create_incident(client)
    assert client.get(f"{BASE_URL}/101").status_code == 200
    cache_redis.reset_mock()

    # Deliberately keep the org-1 repository override and authenticate
    # as org 2 to verify the service fails closed before cache access.
    app.dependency_overrides[get_current_user] = lambda: User(
        user_id=2,
        email="other@example.com",
        full_name="Other Tenant",
        role=UserRole.ADMIN,
        organization_id=2,
    )
    response = client.get(f"{BASE_URL}/101")

    assert repository.organization_id == 1
    assert response.status_code == 404
    cache_redis.get.assert_not_called()
    cache_redis.set.assert_not_called()


def test_missing_incident_is_not_cached(client, cache_redis):
    response = client.get(f"{BASE_URL}/101")
    assert response.status_code == 404
    cache_redis.set.assert_not_called()


def test_failed_commit_does_not_invalidate_cache(
    service, repository, cache_service, cache_redis, unit_of_work
):
    from backend.models.incident import Incident
    import pytest

    repository.add(Incident(101, "Database failure", "P1"))
    service.cache_service = cache_service
    service.get_cached_incident(101, 1)

    unit_of_work.commit.side_effect = RuntimeError("Commit failed")
    with pytest.raises(RuntimeError, match="Commit failed"):
        service.update_incident(101, {"status": "RESOLVED"})

    cache_redis.delete.assert_not_called()
    unit_of_work.rollback.assert_called_once()


def test_open_cache_circuit_preserves_db_and_retries_after_cooldown(
    client, cache_service, cache_redis, monkeypatch
):
    from backend.core.redis_resilience import RedisCircuitBreaker, ResilientRedis

    now = [0.0]
    breaker = RedisCircuitBreaker("incident_cache", 1, 10, lambda: now[0])
    cache_service.redis = ResilientRedis(cache_redis, breaker)
    expected = create_incident(client)
    real_get = cache_redis.get.side_effect
    cache_redis.get.side_effect = ConnectionError("offline")
    for _ in range(3):
        response = client.get(f"{BASE_URL}/101")
        assert response.status_code == 200
        assert response.json() == expected
    cache_redis.get.assert_called_once()
    cache_redis.set.assert_not_called()

    # Continue attempting invalidation during cooldown.
    assert client.patch(f"{BASE_URL}/101", json={"status": "RESOLVED"}).status_code == 200
    assert cache_redis.delete.call_count == 2
    cache_redis.get.side_effect = real_get
    now[0] = 10
    assert client.get(f"{BASE_URL}/101").json()["status"] == "RESOLVED"
    assert breaker.snapshot().state == "closed"
    cache_redis.set.assert_called_once()
