
import hashlib
import json


class IdempotencyConflictError(RuntimeError):
    """An idempotency key was reused for a different request."""


def normalize_idempotency_key(
    key: str | None,
) -> str | None:

    if key is None:
        return None

    key = key.strip()

    if not key or len(key) > 128:
        raise ValueError(
            "Idempotency key must contain "
            "between 1 and 128 characters"
        )

    return key


def hash_idempotency_key(
    key: str | None,
) -> str | None:

    if key is None:
        return None

    return hashlib.sha256(
        key.encode("utf-8")
    ).hexdigest()


def generate_request_fingerprint(
    payload: dict,
) -> str:

    canonical_payload = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )

    return hashlib.sha256(
        canonical_payload.encode("utf-8")
    ).hexdigest()
