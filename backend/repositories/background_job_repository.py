
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.db.models.background_job import (
    BackgroundJob,
    utc_now,
)
from backend.schemas.job import (
    JobStatus,
    JobType,
    PersistentJobResponse,
)


class BackgroundJobRepository:

    def __init__(self, session: Session):
        self._session = session

    def _to_response(
        self,
        job: BackgroundJob,
    ) -> PersistentJobResponse:

        def as_utc(value: datetime | None):
            if value is None:
                return None

            return value.replace(
                tzinfo=timezone.utc
            )

        return PersistentJobResponse(
            job_id=UUID(job.job_id),
            job_type=JobType(job.job_type),
            status=JobStatus(job.status),
            result=job.result,
            error=job.error,
            created_at=as_utc(job.created_at),
            updated_at=as_utc(job.updated_at),
            started_at=as_utc(job.started_at),
            completed_at=as_utc(job.completed_at),
            attempt_count=job.attempt_count,
            max_attempts=job.max_attempts,
            next_retry_at=as_utc(job.next_retry_at),
        )

    def create(
        self,
        job_id: UUID,
        job_type: JobType,
        max_attempts: int = 4,
    ) -> PersistentJobResponse:

        job = BackgroundJob(
            job_id=str(job_id),
            job_type=job_type.value,
            status=JobStatus.PENDING.value,
            attempt_count=0,
            max_attempts=max_attempts,
        )

        self._session.add(job)
        self._session.flush()

        return self._to_response(job)

    def get(
        self,
        job_id: UUID,
    ) -> PersistentJobResponse | None:

        job = self._session.get(
            BackgroundJob,
            str(job_id),
        )

        if job is None:
            return None

        return self._to_response(job)

    def _transition(
        self,
        job_id: UUID,
        expected_status: JobStatus,
        new_status: JobStatus,
        **values,
    ) -> bool:

        statement = (
            update(BackgroundJob)
            .where(
                BackgroundJob.job_id == str(job_id),
                BackgroundJob.status
                == expected_status.value,
            )
            .values(
                status=new_status.value,
                updated_at=utc_now(),
                **values,
            )
        )

        result = self._session.execute(
            statement
        )

        return result.rowcount == 1

    
    def claim(self, job_id: UUID) -> bool:

        statement = (
            update(BackgroundJob)
            .where(
                BackgroundJob.job_id == str(job_id),
                BackgroundJob.status
                == JobStatus.PENDING.value,
                BackgroundJob.attempt_count
                < BackgroundJob.max_attempts,
            )
            .values(
                status=JobStatus.RUNNING.value,
                attempt_count=(
                    BackgroundJob.attempt_count + 1
                ),
                started_at=utc_now(),
                updated_at=utc_now(),
                next_retry_at=None,
            )
        )

        result = self._session.execute(
            statement
        )

        return result.rowcount == 1


    def complete(
        self,
        job_id: UUID,
        result: str,
    ) -> bool:

        return self._transition(
            job_id,
            expected_status=JobStatus.RUNNING,
            new_status=JobStatus.COMPLETED,
            result=result,
            error=None,
            completed_at=utc_now(),
            next_retry_at=None,
        )

    def fail(
        self,
        job_id: UUID,
        error: str,
    ) -> bool:

        return self._transition(
            job_id,
            expected_status=JobStatus.RUNNING,
            new_status=JobStatus.FAILED,
            error=error,
            result=None,
            completed_at=utc_now(),
            next_retry_at=None,
        )

    def fail_submission(
        self,
        job_id: UUID,
        error: str,
    ) -> bool:

        return self._transition(
            job_id,
            expected_status=JobStatus.PENDING,
            new_status=JobStatus.FAILED,
            error=error,
            completed_at=utc_now(),
        )

    def list_pending(
        self,
        limit: int = 100,
    ) -> list[PersistentJobResponse]:

        statement = (
            select(BackgroundJob)
            .where(
                BackgroundJob.status
                == JobStatus.PENDING.value
            )
            .order_by(
                BackgroundJob.created_at,
                BackgroundJob.job_id,
            )
            .limit(limit)
        )

        jobs = self._session.scalars(
            statement
        ).all()

        return [
            self._to_response(job)
            for job in jobs
        ]

    def schedule_retry(
        self,
        job_id: UUID,
        error: str,
        next_retry_at: datetime,
    ) -> bool:

        return self._transition(
            job_id,
            expected_status=JobStatus.RUNNING,
            new_status=JobStatus.RETRY_SCHEDULED,
            error=error,
            next_retry_at=next_retry_at,
        )

    def make_retry_pending(
        self,
        job_id: UUID,
    ) -> bool:

        statement = (
            update(BackgroundJob)
            .where(
                BackgroundJob.job_id == str(job_id),
                BackgroundJob.status
                == JobStatus.RETRY_SCHEDULED.value,
                BackgroundJob.next_retry_at
                <= utc_now(),
            )
            .values(
                status=JobStatus.PENDING.value,
                updated_at=utc_now(),
                next_retry_at=None,
            )
        )

        result = self._session.execute(
            statement
        )

        return result.rowcount == 1

    def list_due_retries(
        self,
        limit: int = 100,
    ) -> list[PersistentJobResponse]:

        statement = (
            select(BackgroundJob)
            .where(
                BackgroundJob.status
                == JobStatus.RETRY_SCHEDULED.value,
                BackgroundJob.next_retry_at
                <= utc_now(),
            )
            .order_by(
                BackgroundJob.next_retry_at,
                BackgroundJob.job_id,
            )
            .limit(limit)
        )

        jobs = self._session.scalars(
            statement
        ).all()

        return [
            self._to_response(job)
            for job in jobs
        ]