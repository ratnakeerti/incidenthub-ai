
import pytest

from backend.services.idempotency import (
    generate_request_fingerprint,
    hash_idempotency_key,
    normalize_idempotency_key,
)


def test_same_payload_same_fingerprint():

    payload = {
        "incident_id": 101,
        "job_type": "incident_analysis",
    }

    assert (
        generate_request_fingerprint(payload)
        == generate_request_fingerprint(payload)
    )


def test_dictionary_order_does_not_matter():

    first = {
        "incident_id": 101,
        "job_type": "incident_analysis",
    }

    second = {
        "job_type": "incident_analysis",
        "incident_id": 101,
    }

    assert (
        generate_request_fingerprint(first)
        == generate_request_fingerprint(second)
    )


def test_different_payloads():

    assert (
        generate_request_fingerprint(
            {"incident_id": 101}
        )
        != generate_request_fingerprint(
            {"incident_id": 102}
        )
    )


def test_optional_key():

    assert normalize_idempotency_key(None) is None

    assert hash_idempotency_key(None) is None


def test_normalize_key():

    assert (
        normalize_idempotency_key(" job-001 ")
        == "job-001"
    )


@pytest.mark.parametrize(
    "key",
    ["", "   ", "a" * 129],
)
def test_invalid_key(key):

    with pytest.raises(ValueError):

        normalize_idempotency_key(key)


def test_key_hash_is_case_sensitive():

    assert (
        hash_idempotency_key("JOB-001")
        != hash_idempotency_key("job-001")
    )


def test_hash_length():

    assert len(
        hash_idempotency_key("job-001")
    ) == 64
