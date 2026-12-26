
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from backend.core.config import get_settings

from backend.core.security import (
    create_access_token,
    decode_access_token
)

def test_create_access_token():

    token = create_access_token(101, "11111111-1111-4111-8111-111111111111")

    assert isinstance(token, str)

    assert len(token.split(".")) == 3

def test_decode_access_token():

    token = create_access_token(101, "11111111-1111-4111-8111-111111111111")

    payload = decode_access_token(token)

    assert payload["sub"] == "101"

    assert payload["type"] == "access"

    assert payload["exp"] > payload["iat"]

def test_invalid_signature():

    token = create_access_token(101, "11111111-1111-4111-8111-111111111111")

    header, payload, signature = token.split(".")

    replacement = (
        "A" if signature[0] != "A" else "B"
    )

    invalid_token = (
        f"{header}.{payload}."
        f"{replacement}{signature[1:]}"
    )

    with pytest.raises(jwt.InvalidSignatureError):

        decode_access_token(invalid_token)

def test_expired_token():

    settings = get_settings()

    token = create_access_token(101, "11111111-1111-4111-8111-111111111111")

    payload = decode_access_token(token)

    now = datetime.now(timezone.utc)

    payload.update({
        "iat": now - timedelta(minutes=20),
        "nbf": now - timedelta(minutes=20),
        "exp": now - timedelta(minutes=5)
    })

    expired_token = jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm
    )

    with pytest.raises(jwt.ExpiredSignatureError):

        decode_access_token(expired_token)

def test_unique_token_identifier():

    token1 = create_access_token(101, "11111111-1111-4111-8111-111111111111")

    token2 = create_access_token(101, "11111111-1111-4111-8111-111111111111")

    assert token1 != token2