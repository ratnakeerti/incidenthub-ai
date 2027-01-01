
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.db.models.background_job import (
    BackgroundJob,
)
from backend.repositories.background_job_repository import (
    BackgroundJobRepository,
)
from backend.schemas.job import (
    JobStatus,
    JobType,
)


@pytest.fixture
def repository():

    engine = create_engine(
        "sqlite+pysqlite:///:memory:"
    )

    BackgroundJob.__table__.create(
        engine
    )

    try:

        with Session(engine) as session:

            yield BackgroundJobRepository(
                session
            )

    finally:

        engine.dispose()


def create_job(repository):

    return repository.create(
        job_id=uuid4(),
        job_type=JobType.INCIDENT_ANALYSIS,
    )


def test_create_job(repository):

    job = create_job(repository)

    assert job.status == JobStatus.PENDING
    assert job.created_at is not None
    assert job.updated_at is not None


def test_get_job(repository):

    job = create_job(repository)

    stored_job = repository.get(
        job.job_id
    )

    assert stored_job == job


def test_get_missing_job(repository):

    assert repository.get(uuid4()) is None


def test_claim_pending_job(repository):

    job = create_job(repository)

    claimed = repository.claim(job.job_id, worker_id="test-worker")
    assert claimed is not None

    stored_job = repository.get(
        job.job_id
    )

    assert stored_job.status == JobStatus.RUNNING
    assert stored_job.started_at is not None
    assert claimed.worker_id == "test-worker"
    assert claimed.execution_token
    assert claimed.lease_expires_at > claimed.started_at
    assert claimed.attempt_count == 1


def test_duplicate_claim_rejected(repository):

    job = create_job(repository)

    claimed = repository.claim(job.job_id, worker_id="test-worker")
    assert claimed is not None

    assert repository.claim(job.job_id, worker_id="another-worker") is None


def test_complete_running_job(repository):

    job = create_job(repository)

    claimed = repository.claim(job.job_id, worker_id="test-worker")
    assert claimed is not None

    assert repository.complete(
        job.job_id,
        result="Analysis completed",
        execution_token=claimed.execution_token,
    )

    stored_job = repository.get(
        job.job_id
    )

    assert stored_job.status == JobStatus.COMPLETED
    assert stored_job.result == "Analysis completed"
    assert stored_job.completed_at is not None


def test_complete_pending_job_rejected(repository):

    job = create_job(repository)

    assert not repository.complete(
        job.job_id,
        result="Invalid completion",
        execution_token="invalid-token",
    )

    stored_job = repository.get(
        job.job_id
    )

    assert stored_job.status == JobStatus.PENDING


def test_fail_running_job(repository):

    job = create_job(repository)

    claimed = repository.claim(job.job_id, worker_id="test-worker")
    assert claimed is not None

    assert repository.fail(
        job.job_id,
        error="AI provider unavailable",
        execution_token=claimed.execution_token,
    )

    stored_job = repository.get(
        job.job_id
    )

    assert stored_job.status == JobStatus.FAILED
    assert stored_job.error is not None
    assert stored_job.completed_at is not None


def test_completed_job_cannot_be_claimed(repository):

    job = create_job(repository)

    claimed = repository.claim(job.job_id, worker_id="test-worker")
    assert claimed is not None

    repository.complete(
        job.job_id,
        result="Completed",
        execution_token=claimed.execution_token,
    )

    assert repository.claim(job.job_id, worker_id="another-worker") is None


def test_list_pending_jobs(repository):

    first = create_job(repository)
    second = create_job(repository)

    repository.claim(first.job_id, worker_id="test-worker")

    pending_jobs = repository.list_pending()

    assert len(pending_jobs) == 1
    assert pending_jobs[0].job_id == second.job_id


def test_schedule_retry(repository):

    job = create_job(repository)
    claimed = repository.claim(job.job_id, worker_id="test-worker")
    assert claimed is not None

    retry_at = datetime.now(timezone.utc).replace(
        tzinfo=None
    ) + timedelta(seconds=30)

    assert repository.schedule_retry(
        job_id=job.job_id,
        error="Temporary failure",
        execution_token=claimed.execution_token,
        next_retry_at=retry_at,
    )

    stored_job = repository.get(job.job_id)

    assert stored_job.status == JobStatus.RETRY_SCHEDULED
    assert stored_job.error == "Temporary failure"
    assert stored_job.next_retry_at == retry_at.replace(
        tzinfo=timezone.utc
    )


def test_list_due_retries(repository):

    due_job = create_job(repository)
    future_job = create_job(repository)
    due_claim = repository.claim(due_job.job_id, worker_id="test-worker")
    assert due_claim is not None
    future_claim = repository.claim(future_job.job_id, worker_id="test-worker")
    assert future_claim is not None

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    assert repository.schedule_retry(
        job_id=due_job.job_id,
        execution_token=due_claim.execution_token,
        error="Due failure",
        next_retry_at=now - timedelta(seconds=1),
    )
    assert repository.schedule_retry(
        job_id=future_job.job_id,
        execution_token=future_claim.execution_token,
        error="Future failure",
        next_retry_at=now + timedelta(seconds=30),
    )

    due_retries = repository.list_due_retries()

    assert [job.job_id for job in due_retries] == [
        due_job.job_id
    ]


def test_fail_confirmed_submission(repository):

    job = create_job(repository)

    assert repository.fail_submission(
        job.job_id,
        error="Confirmed publication failure",
    )

    stored_job = repository.get(
        job.job_id
    )

    assert stored_job.status == JobStatus.FAILED
    assert stored_job.completed_at is not None

def test_stale_execution_token_rejected(repository):
    job = create_job(repository)
    claimed = repository.claim(job.job_id, worker_id="worker-a")
    assert claimed is not None

    assert not repository.complete(
        job.job_id, result="Stale", execution_token="invalid-token"
    )
    assert repository.get(job.job_id).status == JobStatus.RUNNING
    assert repository.complete(
        job.job_id, result="Valid", execution_token=claimed.execution_token
    )

def test_renew_valid_execution_lease(repository):

    job = create_job(repository)

    claimed = repository.claim(
        job.job_id,
        worker_id="worker-1",
        lease_seconds=60,
    )

    assert claimed is not None

    assert repository.renew_lease(
        job_id=job.job_id,
        execution_token=claimed.execution_token,
        lease_seconds=120,
    )

def test_renew_lease_invalid_token(repository):

    job = create_job(repository)

    claimed = repository.claim(
        job.job_id,
        worker_id="worker-1",
    )

    assert claimed is not None

    assert not repository.renew_lease(
        job_id=job.job_id,
        execution_token="invalid-token",
    )

def test_completed_job_lease_cannot_be_renewed(
    repository,
):

    job = create_job(repository)

    claimed = repository.claim(
        job.job_id,
        worker_id="worker-1",
    )

    assert claimed is not None

    assert repository.complete(
        job_id=job.job_id,
        result="Completed",
        execution_token=claimed.execution_token,
    )

    assert not repository.renew_lease(
        job_id=job.job_id,
        execution_token=claimed.execution_token,
    )