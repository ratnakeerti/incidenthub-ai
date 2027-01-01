import pytest

from backend.services.job_backpressure import (
    JobAdmissionPolicy,
    JobCapacityExceededError,
)

def test_capacity_available():

    policy = JobAdmissionPolicy(
        max_outstanding_jobs=100
    )

    policy.validate(50)

def test_capacity_boundary_available():

    policy = JobAdmissionPolicy(
        max_outstanding_jobs=100
    )

    policy.validate(99)

def test_capacity_reached():

    policy = JobAdmissionPolicy(
        max_outstanding_jobs=100
    )

    with pytest.raises(
        JobCapacityExceededError
    ):

        policy.validate(100)

def test_capacity_exceeded():

    policy = JobAdmissionPolicy(
        max_outstanding_jobs=100
    )

    with pytest.raises(
        JobCapacityExceededError
    ):

        policy.validate(101)

def test_invalid_capacity_configuration():

    with pytest.raises(ValueError):

        JobAdmissionPolicy(
            max_outstanding_jobs=0
        )