
import asyncio

from unittest.mock import AsyncMock
from uuid import uuid4

from backend.schemas.job import JobStatus
from backend.services.background_job_service import (
    BackgroundJobService,
)


def test_create_background_job():
    service = BackgroundJobService()

    job = service.create_job()

    assert job.job_id is not None
    assert job.status == JobStatus.PENDING
    assert job.created_at is not None
    assert job.result is None


def test_get_background_job():
    service = BackgroundJobService()

    created_job = service.create_job()

    retrieved_job = service.get_job(
        created_job.job_id
    )

    assert retrieved_job is not None
    assert retrieved_job.job_id == created_job.job_id
    assert retrieved_job.status == JobStatus.PENDING


def test_get_nonexistent_job():
    service = BackgroundJobService()

    result = service.get_job(uuid4())

    assert result is None


def test_process_background_job_success(monkeypatch):
    service = BackgroundJobService()
    job = service.create_job()

    mock_sleep = AsyncMock()

    monkeypatch.setattr(
        "backend.services.background_job_service.asyncio.sleep",
        mock_sleep,
    )

    asyncio.run(
        service.process_job(job.job_id)
    )

    completed_job = service.get_job(job.job_id)

    assert completed_job.status == JobStatus.COMPLETED
    assert completed_job.started_at is not None
    assert completed_job.completed_at is not None
    assert completed_job.result is not None
    assert completed_job.error is None

    mock_sleep.assert_awaited_once_with(10)


def test_process_background_job_failure(monkeypatch):
    service = BackgroundJobService()
    job = service.create_job()

    monkeypatch.setattr(
        "backend.services.background_job_service.asyncio.sleep",
        AsyncMock(
            side_effect=RuntimeError("AI service unavailable")
        ),
    )

    asyncio.run(
        service.process_job(job.job_id)
    )

    failed_job = service.get_job(job.job_id)

    assert failed_job.status == JobStatus.FAILED
    assert failed_job.completed_at is not None
    assert failed_job.error is not None
    assert failed_job.result is None


def test_job_snapshot_isolation():
    service = BackgroundJobService()

    job = service.create_job()

    job.status = JobStatus.COMPLETED

    stored_job = service.get_job(job.job_id)

    assert stored_job.status == JobStatus.PENDING
