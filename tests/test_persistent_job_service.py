
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

from redis.exceptions import ConnectionError
from sqlalchemy import create_engine, select, update
from sqlalchemy.orm import sessionmaker

from backend.db.models.background_job import (
    BackgroundJob,
)
from backend.schemas.job import (
    JobMessage,
    JobStatus,
)
from backend.services.persistent_job_service import (
    PersistentJobService,
)
from backend.services.retry_policy import (
    PermanentJobError,
    RetryableJobError,
)

from backend.services.retry_job_queue import (
    DEAD_LETTER_QUEUE_KEY,
)
from backend.db.models.job_outbox import JobOutbox
from backend.schemas.ai_analysis import (
    AIAnalysisExecutionResult,
    demo_incident,
)
from backend.services.idempotency import (
    IdempotencyConflictError,
)

@pytest.fixture
def job_service():

    engine = create_engine(
        "sqlite+pysqlite:///:memory:"
    )

    BackgroundJob.__table__.create(
        engine
    )

    JobOutbox.__table__.create(engine)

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


def get_outbox_message(service, job_id):

    with service._session_factory() as session:

        statement = (
            select(JobOutbox)
            .where(
                JobOutbox.job_id == str(job_id)
            )
            .order_by(
                JobOutbox.created_at,
                JobOutbox.event_id,
            )
        )

        event = session.scalars(
            statement
        ).first()

        assert event is not None

        return JobMessage.model_validate_json(
            event.payload
        )


def test_submit_job(job_service):

    service, redis_client = job_service

    job = service.submit_job()

    message = get_outbox_message(service, job.job_id)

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

    job = service.submit_job()
    assert get_outbox_message(service, job.job_id).job_id == job.job_id
    redis_client.lpush.assert_not_called()

    stored_job = service.get_job(job.job_id)

    assert stored_job is not None
    assert stored_job.status == JobStatus.PENDING


def test_process_job_success(
    job_service,
    monkeypatch,
):

    service, redis_client = job_service

    job = service.submit_job()

    message = get_outbox_message(service, job.job_id)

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

    message = get_outbox_message(service, job.job_id)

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

    job = service.submit_job()

    message = get_outbox_message(service, job.job_id)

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

    message = get_outbox_message(service, job.job_id)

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

    message = get_outbox_message(service, job.job_id)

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

    message = get_outbox_message(service, job.job_id)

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

    message = get_outbox_message(service, job.job_id)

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


def test_duplicate_submission(job_service):

    service, redis_client = job_service

    first = service.submit_job(
        idempotency_key="duplicate-test"
    )

    second = service.submit_job(
        idempotency_key="duplicate-test"
    )

    assert first.job_id == second.job_id

    with service._session_factory() as session:

        events = session.scalars(
            select(JobOutbox).where(
                JobOutbox.job_id == str(first.job_id)
            )
        ).all()

        assert len(events) == 1

    redis_client.lpush.assert_not_called()

def test_different_idempotency_keys(job_service):

    service, _ = job_service

    first = service.submit_job(
        idempotency_key="first-key"
    )

    second = service.submit_job(
        idempotency_key="second-key"
    )

    assert first.job_id != second.job_id

def test_submission_without_key(job_service):

    service, _ = job_service

    first = service.submit_job()

    second = service.submit_job()

    assert first.job_id != second.job_id

def test_outbox_created_with_job(job_service):

    service, redis_client = job_service

    job = service.submit_job()

    message = get_outbox_message(
        service,
        job.job_id,
    )

    assert message.job_id == job.job_id

    redis_client.lpush.assert_not_called()

def test_outbox_publisher(job_service):

    from backend.workers.outbox_publisher import (
        OutboxPublisher,
    )

    service, redis_client = job_service

    job = service.submit_job()

    publisher = OutboxPublisher(
        service._session_factory,
        redis_client,
    )

    assert publisher.publish_batch() == 1

    redis_client.lpush.assert_called_once()

    with service._session_factory() as session:

        event = session.scalar(
            select(JobOutbox).where(
                JobOutbox.job_id == str(job.job_id)
            )
        )

        assert event.published_at is not None

    assert publisher.publish_batch() == 0

def test_outbox_survives_redis_failure(job_service):

    from redis.exceptions import RedisError

    from backend.workers.outbox_publisher import (
        OutboxPublisher,
    )

    service, redis_client = job_service

    job = service.submit_job()

    redis_client.lpush.side_effect = RedisError(
        "Redis unavailable"
    )

    publisher = OutboxPublisher(
        service._session_factory,
        redis_client,
    )

    assert publisher.publish_batch() == 0

    with service._session_factory() as session:

        event = session.scalar(
            select(JobOutbox).where(
                JobOutbox.job_id == str(job.job_id)
            )
        )

        assert event.published_at is None
        assert event.publish_attempts == 1

    redis_client.lpush.side_effect = None

    assert publisher.publish_batch() == 1
def test_expired_execution_recovery(job_service):
    from backend.repositories.background_job_repository import (
        BackgroundJobRepository,
    )
    from backend.workers.job_recovery_worker import JobRecoveryWorker

    service, redis_client = job_service
    job = service.submit_job()

    with service._session_factory() as session:
        with session.begin():
            repository = BackgroundJobRepository(session)
            first = repository.claim(job.job_id, worker_id="worker-a")
            assert first is not None
            expired_at = (
                datetime.now(timezone.utc) - timedelta(seconds=10)
            ).replace(tzinfo=None)
            session.execute(
                update(BackgroundJob)
                .where(BackgroundJob.job_id == str(job.job_id))
                .values(lease_expires_at=expired_at)
            )

    recovery = JobRecoveryWorker(service._session_factory, redis_client)
    assert recovery.recover_expired_jobs() == 1
    assert service.get_job(job.job_id).status == JobStatus.PENDING

    with service._session_factory() as session:
        with session.begin():
            repository = BackgroundJobRepository(session)
            events = session.scalars(
                select(JobOutbox).where(JobOutbox.job_id == str(job.job_id))
            ).all()
            assert len(events) == 2

            second = repository.claim(job.job_id, worker_id="worker-b")
            assert second is not None
            assert second.attempt_count == 2
            assert second.execution_token != first.execution_token
            assert not repository.complete(
                job.job_id, result="Stale", execution_token=first.execution_token
            )
            assert repository.complete(
                job.job_id, result="Recovered", execution_token=second.execution_token
            )

    assert service.get_job(job.job_id).result == "Recovered"

def test_ai_incident_analysis(job_service):

    service, _ = job_service

    incident = demo_incident()

    job = service.submit_job(
        incident=incident
    )

    message = get_outbox_message(
        service,
        job.job_id,
    )

    assert service.process_job(message)

    stored_job = service.get_job(
        job.job_id
    )

    assert stored_job.status == JobStatus.COMPLETED

    result = (
        AIAnalysisExecutionResult.model_validate_json(
            stored_job.result
        )
    )

    assert result.provider == "mock"

    assert result.analysis.requires_human_review

    assert (
        result.analysis.suggested_severity
        == incident.severity
    )

def test_incident_input_persisted(job_service):

    service, _ = job_service

    incident = demo_incident()

    job = service.submit_job(
        incident=incident
    )

    with service._session_factory() as session:

        stored_job = session.get(
            BackgroundJob,
            str(job.job_id),
        )

        assert stored_job.input_payload is not None

        assert (
            stored_job.input_payload
            == incident.model_dump_json()
        )

def test_incident_idempotency_conflict(job_service):

    service, _ = job_service

    incident = demo_incident()

    service.submit_job(
        idempotency_key="incident-conflict",
        incident=incident,
    )

    changed_incident = incident.model_copy(
        update={
            "title": "Different incident title",
        }
    )

    with pytest.raises(IdempotencyConflictError):

        service.submit_job(
            idempotency_key="incident-conflict",
            incident=changed_incident,
        )

def test_incident_input_not_in_outbox(job_service):

    service, _ = job_service

    incident = demo_incident()

    job = service.submit_job(
        incident=incident
    )

    message = get_outbox_message(
        service,
        job.job_id,
    )

    payload = message.model_dump_json()

    assert incident.description not in payload

    assert incident.title not in payload

    assert message.job_id == job.job_id