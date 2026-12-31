
import logging
import time

from datetime import datetime, timezone

from pydantic import ValidationError
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from backend.db.session import SessionLocal

from backend.repositories.background_job_repository import (
    BackgroundJobRepository,
)

from backend.schemas.job import (
    JobMessage,
    JobStatus,
)

from backend.services.redis_job_queue import (
    create_redis_client,
)

from backend.services.retry_job_queue import (
    RetryJobQueue,
)

from backend.services.persistent_job_service import (
    PERSISTENT_QUEUE_KEY,
)


logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s "
        "%(levelname)s "
        "%(name)s - %(message)s"
    ),
)

logger = logging.getLogger(__name__)


class RetryScheduler:

    def __init__(
        self,
        session_factory,
        redis_client,
    ):
        self._session_factory = session_factory
        self._redis = redis_client

        self._retry_queue = RetryJobQueue(
            redis_client
        )

    def recover_due_retries(self) -> None:

        with self._session_factory() as session:

            repository = BackgroundJobRepository(
                session
            )

            jobs = repository.list_due_retries()

        for job in jobs:

            message = JobMessage(
                job_id=job.job_id,
                job_type=job.job_type,
                created_at=job.created_at,
            )

            if job.next_retry_at is not None:

                self._retry_queue.schedule(
                    message,
                    job.next_retry_at,
                )

    def promote_due_jobs(self) -> int:

        payloads = (
            self._retry_queue.get_due_messages(
                datetime.now(timezone.utc)
            )
        )

        promoted = 0

        for payload in payloads:

            try:

                message = (
                    JobMessage.model_validate_json(
                        payload
                    )
                )

            except ValidationError:

                logger.exception(
                    "Invalid delayed job message"
                )

                self._retry_queue.remove_scheduled(
                    payload
                )

                continue

            with self._session_factory() as session:
                with session.begin():

                    repository = BackgroundJobRepository(
                        session
                    )

                    repository.make_retry_pending(
                        message.job_id
                    )

                    job = repository.get(
                        message.job_id
                    )

            if (
                job is not None
                and job.status == JobStatus.PENDING
            ):

                # Publish before removing the
                # delayed entry.
                self._redis.lpush(
                    PERSISTENT_QUEUE_KEY,
                    payload,
                )

                self._retry_queue.remove_scheduled(
                    payload
                )

                promoted += 1

                logger.info(
                    "Retry promoted: %s",
                    message.job_id,
                )

            elif (
                job is None
                or job.status
                != JobStatus.RETRY_SCHEDULED
            ):

                self._retry_queue.remove_scheduled(
                    payload
                )

            elif job.next_retry_at is not None:

                # Refresh a stale scheduling score.
                self._retry_queue.schedule(
                    message,
                    job.next_retry_at,
                )

        return promoted


def run_scheduler() -> None:

    redis_client = create_redis_client()

    scheduler = RetryScheduler(
        session_factory=SessionLocal,
        redis_client=redis_client,
    )

    logger.info("Retry scheduler started")

    next_recovery = 0.0

    try:

        while True:

            try:

                now = time.monotonic()

                if now >= next_recovery:

                    scheduler.recover_due_retries()

                    next_recovery = now + 5

                scheduler.promote_due_jobs()

                time.sleep(1)

            except (RedisError, SQLAlchemyError):

                logger.exception(
                    "Retry scheduler dependency failure"
                )

                time.sleep(3)

            except Exception:

                logger.exception(
                    "Unexpected scheduler failure"
                )

                time.sleep(3)

    except KeyboardInterrupt:

        logger.info(
            "Retry scheduler shutdown requested"
        )

    finally:

        redis_client.close()


if __name__ == "__main__":
    run_scheduler()
