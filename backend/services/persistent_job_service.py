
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
    ):
        self._session_factory = session_factory
        self._redis = redis_client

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
            raise ValueError(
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

        except Exception:

            logger.exception(
                "Job execution failed: %s",
                job_id,
            )

            # Transaction 3A: persist failure.
            with self._session_factory() as session:
                with session.begin():

                    repository = BackgroundJobRepository(
                        session
                    )

                    updated = repository.fail(
                        job_id,
                        error="Background processing failed",
                    )

            if not updated:
                logger.warning(
                    "Failure transition rejected: %s",
                    job_id,
                )

            return False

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
