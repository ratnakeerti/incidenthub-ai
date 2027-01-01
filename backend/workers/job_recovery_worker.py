
import logging
import time

from datetime import datetime, timezone

from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from backend.db.session import SessionLocal

from backend.schemas.job import (
    JobMessage,
    JobStatus,
)

from backend.repositories.background_job_repository import (
    BackgroundJobRepository,
)

from backend.repositories.job_outbox_repository import (
    JobOutboxRepository,
)

from backend.services.redis_job_queue import (
    create_redis_client,
)

from backend.services.retry_job_queue import (
    RetryJobQueue,
)


logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s %(levelname)s "
        "%(name)s - %(message)s"
    ),
)

logger = logging.getLogger(__name__)


def utc_now():

    return datetime.now(
        timezone.utc
    ).replace(tzinfo=None)


class JobRecoveryWorker:

    def __init__(
        self,
        session_factory,
        redis_client,
    ):

        self._session_factory = session_factory

        self._retry_queue = RetryJobQueue(
            redis_client
        )

    def recover_expired_jobs(self) -> int:

        with self._session_factory() as session:

            repository = BackgroundJobRepository(
                session
            )

            jobs = repository.list_expired_jobs()

        recovered = 0

        for job in jobs:

            failed_job = None

            with self._session_factory() as session:
                with session.begin():

                    repository = BackgroundJobRepository(
                        session
                    )

                    outbox = JobOutboxRepository(
                        session
                    )

                    exhausted = (
                        job.attempt_count
                        >= job.max_attempts
                    )

                    if exhausted:

                        updated = (
                            repository.transition_owned_job(
                                job_id=job.job_id,
                                execution_token=(
                                    job.execution_token
                                ),
                                new_status=JobStatus.FAILED,
                                require_expired=True,
                                error=(
                                    "Execution lease expired; "
                                    "maximum attempts exhausted"
                                ),
                                completed_at=utc_now(),
                                next_retry_at=None,
                            )
                        )

                        if updated:
                            failed_job = repository.get(
                                job.job_id
                            )

                    else:

                        updated = (
                            repository.transition_owned_job(
                                job_id=job.job_id,
                                execution_token=(
                                    job.execution_token
                                ),
                                new_status=JobStatus.PENDING,
                                require_expired=True,
                                error=(
                                    "Previous execution "
                                    "lease expired"
                                ),
                                next_retry_at=None,
                            )
                        )

                        if updated:

                            outbox.create(
                                JobMessage(
                                    job_id=job.job_id,
                                    job_type=job.job_type,
                                    created_at=job.created_at,
                                )
                            )

            if not updated:
                continue

            recovered += 1

            if failed_job is not None:

                try:

                    self._retry_queue.publish_dead_letter(
                        failed_job
                    )

                except RedisError:

                    logger.exception(
                        "Recovery DLQ publication failed: %s",
                        job.job_id,
                    )

            logger.warning(
                "Expired execution recovered: %s",
                job.job_id,
            )

        return recovered

    def recover_pending_jobs(self) -> int:

        with self._session_factory() as session:

            repository = BackgroundJobRepository(
                session
            )

            jobs = repository.list_stale_pending_jobs()

        recovered = 0

        for job in jobs:

            with self._session_factory() as session:
                with session.begin():

                    repository = BackgroundJobRepository(
                        session
                    )

                    outbox = JobOutboxRepository(
                        session
                    )

                    updated = (
                        repository.touch_pending_job(
                            job.job_id
                        )
                    )

                    if updated:

                        outbox.create(
                            JobMessage(
                                job_id=job.job_id,
                                job_type=job.job_type,
                                created_at=job.created_at,
                            )
                        )

                        recovered += 1

        return recovered


def run_recovery_worker() -> None:

    redis_client = create_redis_client()

    worker = JobRecoveryWorker(
        SessionLocal,
        redis_client,
    )

    logger.info("Job recovery worker started")

    try:

        while True:

            try:

                worker.recover_expired_jobs()

                worker.recover_pending_jobs()

                time.sleep(5)

            except (RedisError, SQLAlchemyError):

                logger.exception(
                    "Job recovery dependency failure"
                )

                time.sleep(5)

    except KeyboardInterrupt:

        logger.info(
            "Job recovery worker stopped"
        )

    finally:

        redis_client.close()


if __name__ == "__main__":
    run_recovery_worker()
