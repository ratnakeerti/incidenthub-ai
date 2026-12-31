
import logging
import time

from uuid import UUID, uuid4

from redis import Redis
from redis.exceptions import RedisError

from backend.repositories.background_job_repository import (
    BackgroundJobRepository,
)
from backend.schemas.job import (
    JobMessage,
    JobType,
    PersistentJobResponse,
)
from datetime import (
    datetime,
    timedelta,
    timezone,
)

from backend.services.retry_policy import (
    PermanentJobError,
    RetryPolicy,
    RetryableJobError,
)

from backend.services.retry_job_queue import (
    RetryJobQueue,
)

logger = logging.getLogger(__name__)

PERSISTENT_QUEUE_KEY = (
    "incidenthub:jobs:persistent:pending"
)


class JobPublicationError(RuntimeError):

    def __init__(self, job_id: UUID):
        self.job_id = job_id

        super().__init__(
            f"Job publication outcome uncertain: {job_id}"
        )


class PersistentJobService:

    def __init__(
        self,
        session_factory,
        redis_client: Redis,
        retry_policy: RetryPolicy | None = None,
    ):
        self._session_factory = session_factory
        self._redis = redis_client

        self._retry_policy = (
            retry_policy or RetryPolicy()
        )

        self._retry_queue = RetryJobQueue(
            redis_client
        )

    def submit_job(self) -> PersistentJobResponse:

        job_id = uuid4()

        # Transaction 1: persist job intent.
        with self._session_factory() as session:
            with session.begin():

                repository = BackgroundJobRepository(
                    session
                )

                job = repository.create(
                    job_id=job_id,
                    job_type=JobType.INCIDENT_ANALYSIS,
                    max_attempts=self._retry_policy.max_attempts,
                )

        message = JobMessage(
            job_id=job.job_id,
            job_type=job.job_type,
            created_at=job.created_at,
        )

        # Publish only after the database commit.
        try:
            self._redis.lpush(
                PERSISTENT_QUEUE_KEY,
                message.model_dump_json(),
            )

        except RedisError as exc:

            logger.exception(
                "Job publication uncertain: %s",
                job_id,
            )

            raise JobPublicationError(
                job_id
            ) from exc

        logger.info(
            "Persistent job submitted: %s",
            job_id,
        )

        return job

    def get_job(
        self,
        job_id: UUID,
    ) -> PersistentJobResponse | None:

        with self._session_factory() as session:

            repository = BackgroundJobRepository(
                session
            )

            return repository.get(job_id)

    
    def _execute(
        self,
        job: PersistentJobResponse,
    ) -> str:

        if job.job_type != JobType.INCIDENT_ANALYSIS:

            raise PermanentJobError(
                "Unsupported job type"
            )

        # Simulate external AI processing.
        time.sleep(10)

        return (
            "Persistent incident analysis completed"
        )


    def process_job(
        self,
        message: JobMessage,
    ) -> bool:

        job_id = message.job_id

        # Transaction 2: claim the job.
        with self._session_factory() as session:
            with session.begin():

                repository = BackgroundJobRepository(
                    session
                )

                claimed = repository.claim(
                    job_id
                )

                if not claimed:

                    logger.warning(
                        "Job unavailable or already claimed: %s",
                        job_id,
                    )

                    return False

                job = repository.get(job_id)

                if job is None:
                    raise RuntimeError(
                        "Claimed job not found"
                    )

        # Execute outside the database transaction.
        try:

            result = self._execute(job)

        except Exception as exc:

            logger.exception(
                "Job execution failed: %s",
                job_id,
            )

            self._handle_execution_failure(
                job,
                exc,
            )

            return False

            # # Transaction 3A: persist failure.
            # with self._session_factory() as session:
            #     with session.begin():

            #         repository = BackgroundJobRepository(
            #             session
            #         )

            #         updated = repository.fail(
            #             job_id,
            #             error="Background processing failed",
            #         )

            # if not updated:
            #     logger.warning(
            #         "Failure transition rejected: %s",
            #         job_id,
            #     )

            # return False

        # Transaction 3B: persist success.
        with self._session_factory() as session:
            with session.begin():

                repository = BackgroundJobRepository(
                    session
                )

                updated = repository.complete(
                    job_id,
                    result=result,
                )

        if updated:
            logger.info(
                "Persistent job completed: %s",
                job_id,
            )
        else:
            logger.warning(
                "Completion transition rejected: %s",
                job_id,
            )

        return updated

    def queue_size(self) -> int:

        return self._redis.llen(
            PERSISTENT_QUEUE_KEY
        )


    def _handle_execution_failure(
        self,
        job: PersistentJobResponse,
        error: Exception,
    ) -> None:

        retryable = self._retry_policy.should_retry(
            error=error,
            attempt_count=job.attempt_count,
            max_attempts=job.max_attempts,
        )

        if retryable:

            delay = (
                self._retry_policy.calculate_delay(
                    job.attempt_count
                )
            )

            retry_at = (
                datetime.now(timezone.utc)
                + timedelta(seconds=delay)
            )

            # Match the MySQL DATETIME precision.
            # Round up to avoid scheduling early.
            if retry_at.microsecond:
                retry_at = (
                    retry_at + timedelta(seconds=1)
                ).replace(microsecond=0)

            with self._session_factory() as session:
                with session.begin():

                    repository = BackgroundJobRepository(
                        session
                    )

                    updated = repository.schedule_retry(
                        job_id=job.job_id,
                        error="Temporary processing failure",
                        next_retry_at=retry_at.replace(
                            tzinfo=None
                        ),
                    )

            if not updated:
                return

            message = JobMessage(
                job_id=job.job_id,
                job_type=job.job_type,
                created_at=job.created_at,
            )

            try:

                self._retry_queue.schedule(
                    message,
                    retry_at,
                )

            except RedisError:

                logger.exception(
                    "Retry saved in MySQL but "
                    "Redis scheduling failed: %s",
                    job.job_id,
                )

            logger.info(
                "Retry scheduled: job=%s attempt=%s "
                "retry_at=%s",
                job.job_id,
                job.attempt_count,
                retry_at,
            )

            return

        # Permanent failure or attempts exhausted.
        error_message = (
            "Temporary processing failure; "
            "maximum attempts exhausted"
            if isinstance(error, RetryableJobError)
            else "Background processing failed"
        )

        with self._session_factory() as session:
            with session.begin():

                repository = BackgroundJobRepository(
                    session
                )

                updated = repository.fail(
                    job_id=job.job_id,
                    error=error_message,
                )

                failed_job = (
                    repository.get(job.job_id)
                    if updated
                    else None
                )

        if failed_job is None:
            return

        try:

            self._retry_queue.publish_dead_letter(
                failed_job
            )

        except RedisError:

            logger.exception(
                "Failed job persisted but DLQ "
                "publication failed: %s",
                job.job_id,
            )

        logger.error(
            "Job permanently failed: %s",
            job.job_id,
        )

    def queue_metrics(self) -> dict[str, int]:

        return {
            "pending_messages": self.queue_size(),
            "delayed_messages": (
                self._retry_queue.delayed_count()
            ),
            "dead_letter_messages": (
                self._retry_queue.dead_letter_count()
            ),
        }