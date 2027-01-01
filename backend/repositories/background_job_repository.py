
from datetime import datetime, timezone, timedelta
from uuid import UUID

from sqlalchemy import select, update, func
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
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import or_

from backend.schemas.job import ClaimedJob
from backend.schemas.ai_analysis import (
    IncidentAnalysisRequest,
)

def as_utc(value: datetime | None) -> datetime | None:

    if value is None:
        return None

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)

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
        job_id,
        job_type,
        max_attempts: int = 4,
        idempotency_key_hash: str | None = None,
        request_fingerprint: str | None = None,
        input_payload: str | None = None,
    ):

        job = BackgroundJob(
            job_id=str(job_id),
            job_type=job_type.value,
            status=JobStatus.PENDING.value,
            attempt_count=0,
            max_attempts=max_attempts,
            idempotency_key_hash=idempotency_key_hash,
            request_fingerprint=request_fingerprint,
            input_payload=input_payload,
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

    
    
    def claim(
        self,
        job_id: UUID,
        worker_id: str,
        lease_seconds: int = 60,
    ) -> ClaimedJob | None:

        now = utc_now()

        execution_token = str(uuid4())

        lease_expires_at = (
            now + timedelta(
                seconds=lease_seconds
            )
        )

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
                worker_id=worker_id,
                execution_token=execution_token,
                lease_expires_at=lease_expires_at,
                attempt_count=(
                    BackgroundJob.attempt_count + 1
                ),
                started_at=now,
                updated_at=now,
                next_retry_at=None,
            )
        )

        result = self._session.execute(
            statement
        )

        if result.rowcount != 1:
            return None

        job = self.get(job_id)

        stored_job = self._session.get(
            BackgroundJob,
            str(job_id),
        )

        incident_input = None

        if stored_job.input_payload is not None:

            incident_input = (
                IncidentAnalysisRequest.model_validate_json(
                    stored_job.input_payload
                )
            )

        return ClaimedJob(
            **job.model_dump(),
            worker_id=worker_id,
            execution_token=execution_token,
            lease_expires_at=as_utc(lease_expires_at),
            incident_input=incident_input,
        )


    
    def complete(
        self,
        job_id: UUID,
        result: str,
        execution_token: str,
    ) -> bool:

        return self.transition_owned_job(
            job_id=job_id,
            execution_token=execution_token,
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
        execution_token: str,
    ) -> bool:

        return self.transition_owned_job(
            job_id=job_id,
            execution_token=execution_token,
            new_status=JobStatus.FAILED,
            error=error,
            completed_at=utc_now(),
            next_retry_at=None,
        )

    def schedule_retry(
        self,
        job_id: UUID,
        error: str,
        next_retry_at: datetime,
        execution_token: str,
    ) -> bool:

        return self.transition_owned_job(
            job_id=job_id,
            execution_token=execution_token,
            new_status=JobStatus.RETRY_SCHEDULED,
            error=error,
            next_retry_at=next_retry_at,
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

    def find_by_idempotency_key(
        self,
        key_hash: str,
    ) -> BackgroundJob | None:

        statement = select(
            BackgroundJob
        ).where(
            BackgroundJob.idempotency_key_hash
            == key_hash
        )

        return self._session.scalar(
            statement
        )

    
    def transition_owned_job(
        self,
        job_id: UUID,
        execution_token: str,
        new_status: JobStatus,
        require_expired: bool = False,
        **changes,
    ) -> bool:

        now = utc_now()

        if require_expired:
            lease_condition = (
                BackgroundJob.lease_expires_at
                <= now
            )
        else:
            lease_condition = (
                BackgroundJob.lease_expires_at
                > now
            )

        statement = (
            update(BackgroundJob)
            .where(
                BackgroundJob.job_id == str(job_id),
                BackgroundJob.status
                == JobStatus.RUNNING.value,
                BackgroundJob.execution_token
                == execution_token,
                lease_condition,
            )
            .values(
                status=new_status.value,
                updated_at=now,
                worker_id=None,
                execution_token=None,
                lease_expires_at=None,
                **changes,
            )
        )

        result = self._session.execute(
            statement
        )

        return result.rowcount == 1

    def list_expired_jobs(
        self,
        limit: int = 100,
    ) -> list[ClaimedJob]:

        statement = (
            select(BackgroundJob)
            .where(
                BackgroundJob.status
                == JobStatus.RUNNING.value,
                BackgroundJob.execution_token.is_not(None),
                BackgroundJob.lease_expires_at
                <= utc_now(),
            )
            .order_by(
                BackgroundJob.lease_expires_at
            )
            .limit(limit)
        )

        jobs = self._session.scalars(
            statement
        ).all()

        return [
            ClaimedJob(
                **self._to_response(job).model_dump(),
                worker_id=job.worker_id,
                execution_token=job.execution_token,
                lease_expires_at=as_utc(
                    job.lease_expires_at
                ),
            )
            for job in jobs
        ]


    def list_stale_pending_jobs(
        self,
        older_than_seconds: int = 60,
        limit: int = 100,
    ) -> list[PersistentJobResponse]:

        cutoff = (
            utc_now()
            - timedelta(
                seconds=older_than_seconds
            )
        )

        statement = (
            select(BackgroundJob)
            .where(
                BackgroundJob.status
                == JobStatus.PENDING.value,
                BackgroundJob.updated_at <= cutoff,
            )
            .order_by(
                BackgroundJob.updated_at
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

    def touch_pending_job(
        self,
        job_id: UUID,
        older_than_seconds: int = 60,
    ) -> bool:

        now = utc_now()

        statement = (
            update(BackgroundJob)
            .where(
                BackgroundJob.job_id == str(job_id),
                BackgroundJob.status
                == JobStatus.PENDING.value,
                BackgroundJob.updated_at
                <= now - timedelta(
                    seconds=older_than_seconds
                ),
            )
            .values(updated_at=now)
        )

        result = self._session.execute(
            statement
        )

        return result.rowcount == 1

    def renew_lease(
        self,
        job_id,
        execution_token: str,
        lease_seconds: int = 60,
    ) -> bool:

        if lease_seconds <= 0:

            raise ValueError(
                "Lease duration must be positive"
            )

        now = utc_now()

        statement = (
            update(BackgroundJob)
            .where(
                BackgroundJob.job_id == str(job_id),
                BackgroundJob.status
                == JobStatus.RUNNING.value,
                BackgroundJob.execution_token
                == execution_token,
                BackgroundJob.lease_expires_at > now,
            )
            .values(
                lease_expires_at=(
                    now + timedelta(
                        seconds=lease_seconds
                    )
                ),
                updated_at=now,
            )
        )

        result = self._session.execute(statement)

        return result.rowcount == 1

    def count_outstanding_jobs(self) -> int:
        statement = (
            select(func.count())
            .select_from(BackgroundJob)
            .where(
                BackgroundJob.status.in_(
                    [
                        JobStatus.PENDING.value,
                        JobStatus.RUNNING.value,
                        JobStatus.RETRY_SCHEDULED.value,
                    ]
                )
            )
        )
        return int(
            self._session.scalar(statement) or 0
        )