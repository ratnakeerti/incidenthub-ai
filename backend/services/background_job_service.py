
import asyncio
import logging

from datetime import datetime, timezone
from threading import Lock
from uuid import UUID, uuid4

from backend.schemas.job import JobResponse, JobStatus


logger = logging.getLogger(__name__)


class BackgroundJobService:

    def __init__(self):
        self._jobs: dict[UUID, JobResponse] = {}
        self._lock = Lock()

    def create_job(self) -> JobResponse:
        job = JobResponse(
            job_id=uuid4(),
            status=JobStatus.PENDING,
            created_at=datetime.now(timezone.utc),
        )

        with self._lock:
            self._jobs[job.job_id] = job

        return job.model_copy(deep=True)

    def get_job(self, job_id: UUID) -> JobResponse | None:
        with self._lock:
            job = self._jobs.get(job_id)

            if job is None:
                return None

            return job.model_copy(deep=True)

    def _update_job(self, job_id: UUID, **changes) -> None:
        with self._lock:
            job = self._jobs[job_id]

            self._jobs[job_id] = job.model_copy(
                update=changes
            )

    async def process_job(self, job_id: UUID) -> None:
        try:
            self._update_job(
                job_id,
                status=JobStatus.RUNNING,
                started_at=datetime.now(timezone.utc),
            )

            logger.info(
                "Background job started: %s",
                job_id,
            )

            # Simulate a nonblocking external AI API call.
            await asyncio.sleep(10)

            self._update_job(
                job_id,
                status=JobStatus.COMPLETED,
                result="Simulated incident analysis completed",
                completed_at=datetime.now(timezone.utc),
            )

            logger.info(
                "Background job completed: %s",
                job_id,
            )

        except Exception:
            self._update_job(
                job_id,
                status=JobStatus.FAILED,
                error="Background job processing failed",
                completed_at=datetime.now(timezone.utc),
            )

            logger.exception(
                "Background job failed: %s",
                job_id,
            )


background_job_service = BackgroundJobService()
