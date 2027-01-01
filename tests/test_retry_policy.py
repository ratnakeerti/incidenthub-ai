
import pytest

from backend.services.retry_policy import (
    PermanentJobError,
    RetryPolicy,
    RetryableJobError,
)


def test_exponential_backoff():

    policy = RetryPolicy(
        base_delay=2,
        jitter=False,
    )

    assert policy.calculate_delay(1) == 2
    assert policy.calculate_delay(2) == 4
    assert policy.calculate_delay(3) == 8
    assert policy.calculate_delay(4) == 16


def test_maximum_delay():

    policy = RetryPolicy(
        base_delay=2,
        max_delay=10,
        jitter=False,
    )

    assert policy.calculate_delay(5) == 10


def test_retryable_failure():

    policy = RetryPolicy()

    assert policy.should_retry(
        RetryableJobError("Temporary failure"),
        attempt_count=1,
    )


def test_permanent_failure():

    policy = RetryPolicy()

    assert not policy.should_retry(
        PermanentJobError("Invalid input"),
        attempt_count=1,
    )


def test_attempts_exhausted():

    policy = RetryPolicy(max_attempts=4)

    assert not policy.should_retry(
        RetryableJobError("Temporary failure"),
        attempt_count=4,
    )


def test_unexpected_exception_not_retried():

    policy = RetryPolicy()

    assert not policy.should_retry(
        ValueError("Programming error"),
        attempt_count=1,
    )


def test_jitter(monkeypatch):

    monkeypatch.setattr(
        "backend.services.retry_policy.random.uniform",
        lambda low, high: high / 2,
    )

    policy = RetryPolicy(
        base_delay=2,
        jitter=True,
    )

    assert policy.calculate_delay(3) == 4


def test_invalid_attempt_count():

    policy = RetryPolicy()

    with pytest.raises(ValueError):

        policy.calculate_delay(0)


def test_invalid_configuration():

    with pytest.raises(ValueError):

        RetryPolicy(max_attempts=0)


def test_persisted_attempt_limit():

    policy = RetryPolicy(max_attempts=4)

    assert not policy.should_retry(
        RetryableJobError("Temporary failure"),
        attempt_count=2,
        max_attempts=2,
    )
