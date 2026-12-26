"""Unit tests for the Redis deny-only cache and JWT session claim."""
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
from uuid import uuid4

import jwt
import pytest
from fakeredis import FakeRedis
from redis import Redis
from redis.exceptions import ConnectionError

from backend.core.cache_keys import CacheKeys
from backend.core.config import get_settings
from backend.core.security import create_access_token, decode_access_token
from backend.services.session_revocation_cache import SessionRevocationCache


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def test_revocation_key_and_ttl():
    redis = FakeRedis(decode_responses=True)
    cache = SessionRevocationCache(redis)
    sid = str(uuid4())
    key = f"incidenthub:v1:auth:revoked:101:{sid}"

    assert not cache.is_revoked(101, sid)
    cache.mark_revoked(101, sid, now() + timedelta(seconds=120))
    assert CacheKeys.revoked_session(101, sid) == key
    assert redis.get(key) == "1"
    assert 0 < redis.ttl(key) <= 120
    assert cache.is_revoked(101, sid)
    assert not cache.is_revoked(102, sid)
    assert not cache.is_revoked(101, str(uuid4()))


def test_expired_session_does_not_create_marker():
    redis = Mock(spec=Redis)
    SessionRevocationCache(redis).mark_revoked(
        101, str(uuid4()), now() - timedelta(seconds=1)
    )
    redis.set.assert_not_called()


def test_redis_errors_are_cache_misses_not_authorization():
    redis = Mock(spec=Redis)
    redis.exists.side_effect = ConnectionError("offline")
    redis.set.side_effect = ConnectionError("offline")
    cache = SessionRevocationCache(redis)

    assert cache.is_revoked(101, str(uuid4())) is False
    cache.mark_revoked(101, str(uuid4()), now() + timedelta(days=1))


def test_jwt_session_id_stable_and_token_id_unique():
    sid = str(uuid4())
    a = decode_access_token(create_access_token(101, sid))
    b = decode_access_token(create_access_token(101, sid))
    assert a["sid"] == b["sid"] == sid
    assert a["jti"] != b["jti"]


@pytest.mark.parametrize("invalid_sid", [None, 123, "", "not-a-uuid", "11111111-1111-1111-8111-111111111111"])
def test_invalid_session_claim(invalid_sid):
    payload = decode_access_token(create_access_token(101, str(uuid4())))
    payload["sid"] = invalid_sid
    settings = get_settings()
    token = jwt.encode(payload, settings.jwt_secret_key.get_secret_value(), algorithm=settings.jwt_algorithm)
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token)


def test_legacy_jwt_without_session_claim_rejected():
    payload = decode_access_token(create_access_token(101, str(uuid4())))
    del payload["sid"]
    settings = get_settings()
    legacy = jwt.encode(payload, settings.jwt_secret_key.get_secret_value(), algorithm=settings.jwt_algorithm)
    with pytest.raises(jwt.MissingRequiredClaimError):
        decode_access_token(legacy)
