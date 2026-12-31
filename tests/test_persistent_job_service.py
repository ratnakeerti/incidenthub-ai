
from unittest.mock import Mock

import pytest

from redis.exceptions import ConnectionError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.db.models.background_job import (
    BackgroundJob,
)
from backend.schemas.job import (
    JobMessage,
    JobStatus,
)
from backend.services.persistent_job_service import (
    JobPublicationError,
    PERSISTENT_QUEUE_KEY,
    PersistentJobService,
)
from backend.services.retry_policy import (
    PermanentJobError,
    RetryableJobError,
)

from backend.services.retry_job_queue import (
    DEAD_LETTER_QUEUE_KEY,
)

@pytest.fixture
def job_service():

    engine = create_engine(
        "sqlite+pysqlite:///:memory:"
    )

    BackgroundJob.__table__.create(
        engine
    )

    session_factory = sessionmaker(
        bind=engine
    )

    redis_client = Mock()

    service = PersistentJobService(
        session_factory=session_factory,
        redis_client=redis_client,
    )

    try:

        yield service, redis_client

    finally:

        engine.dispose()


def get_published_message(redis_client):

    queue_key, payload = (
        redis_client.lpush.call_args.args
    )

    assert queue_key == PERSISTENT_QUEUE_KEY

    return JobMessage.model_validate_json(
        payload
    )


def test_submit_job(job_service):

    service, redis_client = job_service

    job = service.submit_job()

    message = get_published_message(
        redis_client
    )

    assert job.status == JobStatus.PENDING
    assert message.job_id == job.job_id

    stored_job = service.get_job(
        job.job_id
    )

    assert stored_job is not None
    assert stored_job.status == JobStatus.PENDING


def test_publication_failure_retains_job(
    job_service,
):

    service, redis_client = job_service

    redis_client.lpush.side_effect = (
        ConnectionError("Redis unavailable")
    )

    with pytest.raises(JobPublicationError) as exc:

        service.submit_job()

    stored_job = service.get_job(
        exc.value.job_id
    )

    assert stored_job is not None
    assert stored_job.status == JobStatus.PENDING


def test_process_job_success(
    job_service,
    monkeypatch,
):

    service, redis_client = job_service

    job = service.submit_job()

    message = get_published_message(
        redis_client
    )

    monkeypatch.setattr(
        service,
        "_execute",
        lambda job: "Analysis completed",
    )

    assert service.process_job(message)

    stored_job = service.get_job(
        job.job_id
    )

    assert stored_job.status == JobStatus.COMPLETED
    assert stored_job.result == "Analysis completed"


def test_process_job_failure(
    job_service,
    monkeypatch,
):

    service, redis_client = job_service

    job = service.submit_job()

    message = get_published_message(
        redis_client
    )

    def fail_execution(job):

        raise RuntimeError(
            "AI provider unavailable"
        )

    monkeypatch.setattr(
        service,
        "_execute",
        fail_execution,
    )

    assert not service.process_job(message)

    stored_job = service.get_job(
        job.job_id
    )

    assert stored_job.status == JobStatus.FAILED
    assert stored_job.error is not None


def test_duplicate_job_execution(
    job_service,
    monkeypatch,
):

    service, redis_client = job_service

    service.submit_job()

    message = get_published_message(
        redis_client
    )

    execute = Mock(
        return_value="Analysis completed"
    )

    monkeypatch.setattr(
        service,
        "_execute",
        execute,
    )

    assert service.process_job(message)

    assert not service.process_job(message)

    execute.assert_called_once()


def test_status_retrieval_without_redis(
    job_service,
):

    service, redis_client = job_service

    job = service.submit_job()

    redis_client.get.side_effect = (
        ConnectionError("Redis unavailable")
    )

    stored_job = service.get_job(
        job.job_id
    )

    assert stored_job is not None

    redis_client.get.assert_not_called()



def test_retryable_failure_schedules_retry(
    job_service,
    monkeypatch,
):

    service, redis_client = job_service

    job = service.submit_job()

    message = get_published_message(
        redis_client
    )

    def fail_temporarily(job):

        raise RetryableJobError(
            "Provider unavailable"
        )

    monkeypatch.setattr(
        service,
        "_execute",
        fail_temporarily,
    )

    assert not service.process_job(message)

    stored_job = service.get_job(
        job.job_id
    )

    assert (
        stored_job.status
        == JobStatus.RETRY_SCHEDULED
    )

    assert stored_job.attempt_count == 1
    assert stored_job.next_retry_at is not None

    redis_client.zadd.assert_called_once()


def test_permanent_failure_goes_to_dlq(
    job_service,
    monkeypatch,
):

    service, redis_client = job_service

    job = service.submit_job()

    message = get_published_message(
        redis_client
    )

    def fail_permanently(job):

        raise PermanentJobError(
            "Invalid input"
        )

    monkeypatch.setattr(
        service,
        "_execute",
        fail_permanently,
    )

    assert not service.process_job(message)

    stored_job = service.get_job(
        job.job_id
    )

    assert stored_job.status == JobStatus.FAILED
    assert stored_job.attempt_count == 1

    key, _ = (
        redis_client.lpush.call_args.args
    )

    assert key == DEAD_LETTER_QUEUE_KEY

    redis_client.zadd.assert_not_called()


def test_success_increments_attempt_count(
    job_service,
    monkeypatch,
):

    service, redis_client = job_service

    job = service.submit_job()

    message = get_published_message(
        redis_client
    )

    monkeypatch.setattr(
        service,
        "_execute",
        lambda job: "Completed",
    )

    assert service.process_job(message)

    stored_job = service.get_job(
        job.job_id
    )

    assert stored_job.attempt_count == 1
    assert stored_job.status == JobStatus.COMPLETED


def test_duplicate_does_not_increment_attempt(
    job_service,
    monkeypatch,
):

    service, redis_client = job_service

    job = service.submit_job()

    message = get_published_message(
        redis_client
    )

    monkeypatch.setattr(
        service,
        "_execute",
        lambda job: "Completed",
    )

    assert service.process_job(message)

    assert not service.process_job(message)

    stored_job = service.get_job(
        job.job_id
    )

    assert stored_job.attempt_count == 1
