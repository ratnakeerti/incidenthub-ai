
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

    assert repository.claim(job.job_id)

    stored_job = repository.get(
        job.job_id
    )

    assert stored_job.status == JobStatus.RUNNING
    assert stored_job.started_at is not None


def test_duplicate_claim_rejected(repository):

    job = create_job(repository)

    assert repository.claim(job.job_id)

    assert not repository.claim(job.job_id)


def test_complete_running_job(repository):

    job = create_job(repository)

    repository.claim(job.job_id)

    assert repository.complete(
        job.job_id,
        result="Analysis completed",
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
    )

    stored_job = repository.get(
        job.job_id
    )

    assert stored_job.status == JobStatus.PENDING


def test_fail_running_job(repository):

    job = create_job(repository)

    repository.claim(job.job_id)

    assert repository.fail(
        job.job_id,
        error="AI provider unavailable",
    )

    stored_job = repository.get(
        job.job_id
    )

    assert stored_job.status == JobStatus.FAILED
    assert stored_job.error is not None
    assert stored_job.completed_at is not None


def test_completed_job_cannot_be_claimed(repository):

    job = create_job(repository)

    repository.claim(job.job_id)

    repository.complete(
        job.job_id,
        result="Completed",
    )

    assert not repository.claim(job.job_id)


def test_list_pending_jobs(repository):

    first = create_job(repository)
    second = create_job(repository)

    repository.claim(first.job_id)

    pending_jobs = repository.list_pending()

    assert len(pending_jobs) == 1
    assert pending_jobs[0].job_id == second.job_id


def test_schedule_retry(repository):

    job = create_job(repository)
    repository.claim(job.job_id)

    retry_at = datetime.now(timezone.utc).replace(
        tzinfo=None
    ) + timedelta(seconds=30)

    assert repository.schedule_retry(
        job_id=job.job_id,
        error="Temporary failure",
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
    repository.claim(due_job.job_id)
    repository.claim(future_job.job_id)

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    assert repository.schedule_retry(
        job_id=due_job.job_id,
        error="Due failure",
        next_retry_at=now - timedelta(seconds=1),
    )
    assert repository.schedule_retry(
        job_id=future_job.job_id,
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
