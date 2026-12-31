
from datetime import datetime, timezone
from unittest.mock import MagicMock
from uuid import uuid4

from backend.schemas.job import (
    JobMessage,
    JobResponse,
    JobStatus,
    JobType,
)
from backend.services.redis_job_queue import (
    QUEUE_KEY,
)
from backend.services.redis_job_service import (
    RedisJobService,
)


def test_create_job():
    redis_client = MagicMock()

    pipeline = (
        redis_client.pipeline
        .return_value.__enter__.return_value
    )

    service = RedisJobService(redis_client)

    job = service.create_job()

    assert job.status == JobStatus.PENDING

    redis_client.pipeline.assert_called_once_with(
        transaction=True
    )

    pipeline.set.assert_called_once()
    pipeline.lpush.assert_called_once()
    pipeline.execute.assert_called_once()

    queue_key, payload = (
        pipeline.lpush.call_args.args
    )

    message = JobMessage.model_validate_json(
        payload
    )

    assert queue_key == QUEUE_KEY
    assert message.job_id == job.job_id

    assert (
        message.job_type
        == JobType.INCIDENT_ANALYSIS
    )


def test_get_job():
    redis_client = MagicMock()

    job = JobResponse(
        job_id=uuid4(),
        status=JobStatus.PENDING,
        created_at=datetime.now(timezone.utc),
    )

    redis_client.get.return_value = (
        job.model_dump_json()
    )

    service = RedisJobService(redis_client)

    result = service.get_job(job.job_id)

    assert result == job


def test_get_missing_job():
    redis_client = MagicMock()
    redis_client.get.return_value = None

    service = RedisJobService(redis_client)

    assert service.get_job(uuid4()) is None


def test_process_job_success(monkeypatch):
    redis_client = MagicMock()
    service = RedisJobService(redis_client)

    job = JobResponse(
        job_id=uuid4(),
        status=JobStatus.PENDING,
        created_at=datetime.now(timezone.utc),
    )

    message = JobMessage(
        job_id=job.job_id,
        job_type=JobType.INCIDENT_ANALYSIS,
        created_at=job.created_at,
    )

    state = {
        service._job_key(job.job_id):
            job.model_dump_json()
    }

    redis_client.get.side_effect = state.get

    def save_job(key, payload):
        state[key] = payload
        return True

    redis_client.set.side_effect = save_job

    monkeypatch.setattr(
        "backend.services.redis_job_service.time.sleep",
        lambda seconds: None,
    )

    service.process_job(message)

    result = service.get_job(job.job_id)

    assert result.status == JobStatus.COMPLETED
    assert result.started_at is not None
    assert result.completed_at is not None
    assert result.result is not None
    assert result.error is None


def test_process_job_failure(monkeypatch):
    redis_client = MagicMock()
    service = RedisJobService(redis_client)

    job = JobResponse(
        job_id=uuid4(),
        status=JobStatus.PENDING,
        created_at=datetime.now(timezone.utc),
    )

    message = JobMessage(
        job_id=job.job_id,
        job_type=JobType.INCIDENT_ANALYSIS,
        created_at=job.created_at,
    )

    state = {
        service._job_key(job.job_id):
            job.model_dump_json()
    }

    redis_client.get.side_effect = state.get

    def save_job(key, payload):
        state[key] = payload
        return True

    redis_client.set.side_effect = save_job

    def fail_processing(seconds):
        raise RuntimeError(
            "Simulated AI provider failure"
        )

    monkeypatch.setattr(
        "backend.services.redis_job_service.time.sleep",
        fail_processing,
    )

    service.process_job(message)

    result = service.get_job(job.job_id)

    assert result.status == JobStatus.FAILED
    assert result.error is not None
    assert result.completed_at is not None
    assert result.result is None
