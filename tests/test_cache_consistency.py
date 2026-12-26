"""Lesson 1.10.3: transaction ordering, invalidation and TTL jitter."""
import json
import logging
from unittest.mock import Mock

import pytest
from redis.exceptions import ConnectionError

from backend.core.cache_keys import CacheKeys
from backend.models.incident import Incident
from backend.services.cache_service import CacheService

KEY = CacheKeys.incident(1, 101)
BASE_URL = "/api/v1/incidents"
PAYLOAD = {"incident_id": 101, "title": "Database failure", "severity": "P1"}


@pytest.mark.parametrize("jitter", [0, 15, 30])
def test_default_ttl_jitter_is_bounded(monkeypatch, jitter):
    redis = Mock()
    redis.set.return_value = True
    random_offset = Mock(return_value=jitter)
    monkeypatch.setattr("backend.services.cache_service.randint", random_offset)
    cache = CacheService(redis, default_ttl=300, ttl_jitter_seconds=30)

    assert cache.set(KEY, {"id": 101}) is True
    redis.set.assert_called_once_with(KEY, json.dumps({"id": 101}), ex=300-jitter)
    random_offset.assert_called_once_with(0, 30)


def test_explicit_ttl_is_not_jittered(monkeypatch):
    redis = Mock()
    offset = Mock()
    monkeypatch.setattr("backend.services.cache_service.randint", offset)
    cache = CacheService(redis, default_ttl=300, ttl_jitter_seconds=30)
    cache.set(KEY, {"id": 101}, ttl=60)
    assert redis.set.call_args.kwargs["ex"] == 60
    offset.assert_not_called()


def test_small_default_ttl_remains_positive(monkeypatch):
    redis = Mock()
    monkeypatch.setattr("backend.services.cache_service.randint", lambda low, high: high)
    cache = CacheService(redis, default_ttl=3, ttl_jitter_seconds=30)
    cache.set(KEY, {"id": 101})
    assert redis.set.call_args.kwargs["ex"] == 1


def test_negative_jitter_is_invalid():
    with pytest.raises(ValueError, match="jitter"):
        CacheService(Mock(), ttl_jitter_seconds=-1)


@pytest.mark.parametrize("operation", ["create", "update", "delete"])
def test_invalidation_runs_after_commit(operation, service, repository, cache_service, cache_redis, unit_of_work):
    if operation != "create":
        repository.add(Incident(101, "Database failure", "P1"))

    service.cache_service = cache_service
    events = []
    unit_of_work.commit.side_effect = lambda: events.append("commit")
    cache_redis.delete.side_effect = lambda key: events.append("invalidate") or 1

    if operation == "create":
        service.create_incident(Incident(101, "Database failure", "P1"))
    elif operation == "update":
        service.update_incident(101, {"status": "RESOLVED"})
    else:
        service.delete_incident(101)

    assert events == ["commit", "invalidate"]
    cache_redis.delete.assert_called_once_with(KEY)
    unit_of_work.rollback.assert_not_called()


@pytest.mark.parametrize("operation", ["create", "update", "delete"])
def test_commit_failure_never_invalidates(operation, service, repository, cache_service, cache_redis, unit_of_work):
    if operation != "create":
        repository.add(Incident(101, "Database failure", "P1"))
    service.cache_service = cache_service
    unit_of_work.commit.side_effect = RuntimeError("commit failed")

    with pytest.raises(RuntimeError, match="commit failed"):
        if operation == "create":
            service.create_incident(Incident(101, "Database failure", "P1"))
        elif operation == "update":
            service.update_incident(101, {"status": "RESOLVED"})
        else:
            service.delete_incident(101)

    cache_redis.delete.assert_not_called()
    unit_of_work.rollback.assert_called_once()


@pytest.mark.parametrize("operation,expected_code", [("create", 201), ("update", 200), ("delete", 204)])
def test_redis_invalidation_failure_does_not_undo_commit(
    operation, expected_code, client, repository, cache_redis, unit_of_work, caplog
):
    if operation != "create":
        assert client.post(BASE_URL, json=PAYLOAD).status_code == 201
        assert client.get(f"{BASE_URL}/101").status_code == 200

    unit_of_work.reset_mock()
    cache_redis.reset_mock()
    cache_redis.delete.side_effect = ConnectionError("Redis unavailable")

    with caplog.at_level(logging.WARNING, logger="backend.services.incident_service"):
        if operation == "create":
            response = client.post(BASE_URL, json=PAYLOAD)
        elif operation == "update":
            response = client.patch(f"{BASE_URL}/101", json={"status": "RESOLVED"})
        else:
            response = client.delete(f"{BASE_URL}/101")

    assert response.status_code == expected_code
    unit_of_work.commit.assert_called_once()
    unit_of_work.rollback.assert_not_called()
    cache_redis.delete.assert_called_once_with(KEY)
    assert "Cache invalidation failed after database commit" in caplog.text
    if operation == "delete":
        assert repository.get_by_id(101) is None
    else:
        assert repository.get_by_id(101).status == ("RESOLVED" if operation == "update" else "OPEN")


def test_recreated_incident_drops_old_cache_entry(client, cache_redis):
    cache_redis.set(
        KEY,
        json.dumps({"id": 101, "title": "Old incident", "severity": "P4", "status": "RESOLVED"}),
        ex=300,
    )
    assert client.post(BASE_URL, json=PAYLOAD).status_code == 201
    assert cache_redis.get(KEY) is None
    response = client.get(f"{BASE_URL}/101")
    assert response.status_code == 200
    assert response.json()["title"] == PAYLOAD["title"]
    assert response.json()["status"] == "OPEN"
