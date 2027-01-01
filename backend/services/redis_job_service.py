
import logging
import time

from datetime import datetime, timezone
from uuid import UUID, uuid4

from redis import Redis

from backend.schemas.job import (
    JobMessage,
    JobResponse,
    JobStatus,
    JobType,
)
from backend.services.redis_job_queue import (
    QUEUE_KEY,
    RedisJobQueue,
)


logger = logging.getLogger(__name__)

JOB_KEY_PREFIX = "incidenthub:jobs:status:"


class RedisJobService:

    def __init__(self, redis_client: Redis):
        self._redis = redis_client
        self._queue = RedisJobQueue(redis_client)

    def _job_key(self, job_id: UUID) -> str:
        return f"{JOB_KEY_PREFIX}{job_id}"

    def create_job(self) -> JobResponse:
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

        with self._redis.pipeline(
            transaction=True
        ) as pipeline:

            pipeline.set(
                self._job_key(job.job_id),
                job.model_dump_json(),
            )

            pipeline.lpush(
                QUEUE_KEY,
                message.model_dump_json(),
            )

            pipeline.execute()

        logger.info(
            "Job submitted: %s",
            job.job_id,
        )

        return job

    def get_job(
        self,
        job_id: UUID,
    ) -> JobResponse | None:

        payload = self._redis.get(
            self._job_key(job_id)
        )

        if payload is None:
            return None

        return JobResponse.model_validate_json(
            payload
        )

    def _update_job(
        self,
        job_id: UUID,
        **changes,
    ) -> None:

        job = self.get_job(job_id)

        if job is None:
            raise ValueError(
                f"Job not found: {job_id}"
            )

        updated_job = job.model_copy(
            update=changes
        )

        self._redis.set(
            self._job_key(job_id),
            updated_job.model_dump_json(),
        )

    def process_job(
        self,
        message: JobMessage,
    ) -> None:

        job_id = message.job_id

        try:
            self._update_job(
                job_id,
                status=JobStatus.RUNNING,
                started_at=datetime.now(timezone.utc),
            )

            logger.info(
                "Processing job: %s",
                job_id,
            )

            if message.job_type != JobType.INCIDENT_ANALYSIS:
                raise ValueError(
                    "Unsupported job type"
                )

            # Simulate a blocking external AI SDK.
            time.sleep(10)

            self._update_job(
                job_id,
                status=JobStatus.COMPLETED,
                result="Redis worker analysis completed",
                completed_at=datetime.now(timezone.utc),
            )

            logger.info(
                "Job completed: %s",
                job_id,
            )

        except Exception:
            logger.exception(
                "Job execution failed: %s",
                job_id,
            )

            self._update_job(
                job_id,
                status=JobStatus.FAILED,
                error="Background processing failed",
                completed_at=datetime.now(timezone.utc),
            )

    def queue_size(self) -> int:
        return self._queue.size()
