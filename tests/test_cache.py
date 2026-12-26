import json
from unittest.mock import Mock

import pytest
from redis.exceptions import ConnectionError

from backend.core.cache import RedisCache
from backend.services.cache_service import CacheService


@pytest.fixture
def redis_client():
    return Mock()


@pytest.fixture(params=[RedisCache, CacheService], ids=["legacy", "active"])
def cache(redis_client, request):
    return request.param(redis_client)


def test_cache_hit(cache, redis_client):

    incident = {
        "id": 101,
        "status": "OPEN",
    }

    redis_client.get.return_value = json.dumps(
        incident
    )

    result = cache.get("incident:101")

    assert result == incident

    redis_client.get.assert_called_once_with(
        "incident:101"
    )


def test_cache_miss(cache, redis_client):

    redis_client.get.return_value = None

    result = cache.get("incident:101")

    assert result is None


def test_cache_set(cache, redis_client):

    incident = {
        "id": 101,
        "status": "OPEN",
    }

    redis_client.set.return_value = True

    result = cache.set(
        "incident:101",
        incident,
        ttl=300,
    )

    assert result is True

    redis_client.set.assert_called_once_with(
        "incident:101",
        json.dumps(incident),
        ex=300,
    )


def test_cache_delete(cache, redis_client):

    redis_client.delete.return_value = 1

    assert cache.delete("incident:101") is True

    redis_client.delete.assert_called_once_with(
        "incident:101"
    )


def test_cache_read_failure(cache, redis_client):

    redis_client.get.side_effect = ConnectionError(
        "Redis unavailable"
    )

    assert cache.get("incident:101") is None


def test_cache_write_failure(cache, redis_client):

    redis_client.set.side_effect = ConnectionError(
        "Redis unavailable"
    )

    assert cache.set(
        "incident:101",
        {"id": 101},
    ) is False


def test_cache_delete_failure(cache, redis_client):

    redis_client.delete.side_effect = ConnectionError(
        "Redis unavailable"
    )

    assert cache.delete("incident:101") is False


def test_invalid_cached_json(cache, redis_client):

    redis_client.get.return_value = "invalid-json"

    assert cache.get("incident:101") is None


def test_invalid_ttl(cache):

    with pytest.raises(ValueError):
        cache.set(
            "incident:101",
            {"id": 101},
            ttl=0,
        )