from unittest.mock import Mock

import pytest
from redis.exceptions import ConnectionError

from backend.core.config import get_settings
from backend.core.redis_client import _new_redis_client, get_redis_client, get_resilient_redis_client


def test_raw_client_has_configured_timeouts_and_no_transparent_replay(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "redis_connect_timeout_seconds", 0.3)
    monkeypatch.setattr(settings, "redis_socket_timeout_seconds", 0.4)
    monkeypatch.setattr(settings, "redis_max_connections", 7)
    client = _new_redis_client(settings, "redis://localhost:6379/0")
    try:
        kwargs = client.connection_pool.connection_kwargs
        assert kwargs["socket_connect_timeout"] == 0.3
        assert kwargs["socket_timeout"] == 0.4
        assert client.connection_pool.max_connections == 7
        # Verify actual retry object without calling a Redis server.
        operation = Mock(side_effect=ConnectionError("ambiguous command outcome"))
        with pytest.raises(ConnectionError):
            kwargs["retry"].call_with_retry(operation, lambda error: None)
        operation.assert_called_once()
    finally:
        client.close()


def test_process_workloads_share_pool_but_not_breaker():
    incident = get_resilient_redis_client("incident_cache")
    session = get_resilient_redis_client("session_revocation")
    assert incident is get_resilient_redis_client("incident_cache")
    assert incident.client is session.client is get_redis_client()
    assert incident.breaker is not session.breaker
