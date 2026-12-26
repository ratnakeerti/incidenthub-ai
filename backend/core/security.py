import secrets
import hashlib

from pwdlib import PasswordHash


password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:

    return password_hasher.hash(password)


def verify_password(
    password: str,
    hashed_password: str
) -> bool:

    return password_hasher.verify(
        password,
        hashed_password
    )


from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import jwt

from backend.core.config import get_settings

def create_access_token(user_id: int, session_id: str) -> str:

    settings = get_settings()

    now = datetime.now(timezone.utc)

    expires_at = now + timedelta(
        minutes=settings.jwt_access_token_expire_minutes
    )

    payload = {
        "sub": str(user_id),
        "iat": now,
        "nbf": now,
        "exp": expires_at,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "jti": str(uuid4()),
        "sid": session_id,
        "type": "access"
    }

    return jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm
    )

def decode_access_token(token: str) -> dict:

    settings = get_settings()

    payload = jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        options={
            "require": [
                "sub", "iat", "nbf", "exp",
                "iss", "aud", "jti", "sid", "type"
            ]
        }
    )

    if payload["type"] != "access":

        raise jwt.InvalidTokenError(
            "Invalid token type"
        )

    subject = payload["sub"]

    if (
        not isinstance(subject, str)
        or not subject.isascii()
        or not subject.isdigit()
        or int(subject) <= 0
    ):

        raise jwt.InvalidTokenError(
            "Invalid token subject"
        )

    # Match the existing UUID4 refresh-token family identifiers.
    session_id = payload["sid"]
    try:
        if not isinstance(session_id, str):
            raise ValueError("Invalid session ID")
        parsed = UUID(session_id)
        if parsed.version != 4 or str(parsed) != session_id:
            raise ValueError("Invalid session ID")
    except (ValueError, AttributeError):
        raise jwt.InvalidTokenError("Invalid session ID") from None

    return payload

def generate_refresh_token() -> str:

    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:

    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()