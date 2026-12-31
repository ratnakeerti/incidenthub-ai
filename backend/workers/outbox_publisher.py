
import logging
import time

from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from backend.db.session import SessionLocal

from backend.repositories.job_outbox_repository import (
    JobOutboxRepository,
)

from backend.services.redis_job_queue import (
    create_redis_client,
)

from backend.services.persistent_job_service import (
    PERSISTENT_QUEUE_KEY,
)


logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s %(levelname)s "
        "%(name)s - %(message)s"
    ),
)

logger = logging.getLogger(__name__)


class OutboxPublisher:

    def __init__(
        self,
        session_factory,
        redis_client,
    ):

        self._session_factory = session_factory
        self._redis = redis_client

    def publish_batch(
        self,
        limit: int = 100,
    ) -> int:

        with self._session_factory() as session:

            repository = JobOutboxRepository(
                session
            )

            events = [
                (event.event_id, event.payload)
                for event in
                repository.list_unpublished(limit)
            ]

        published = 0

        for event_id, payload in events:

            try:

                self._redis.lpush(
                    PERSISTENT_QUEUE_KEY,
                    payload,
                )

            except RedisError:

                with self._session_factory() as session:
                    with session.begin():

                        repository = JobOutboxRepository(
                            session
                        )

                        repository.record_publish_failure(
                            event_id
                        )

                logger.exception(
                    "Outbox publication failed: %s",
                    event_id,
                )

                # Avoid repeatedly calling Redis
                # during an infrastructure outage.
                break

            with self._session_factory() as session:
                with session.begin():

                    repository = JobOutboxRepository(
                        session
                    )

                    repository.mark_published(
                        event_id
                    )

            published += 1

            logger.info(
                "Outbox event published: %s",
                event_id,
            )

        return published


def run_publisher() -> None:

    redis_client = create_redis_client()

    publisher = OutboxPublisher(
        SessionLocal,
        redis_client,
    )

    logger.info("Outbox publisher started")

    try:

        while True:

            try:

                publisher.publish_batch()

                time.sleep(1)

            except (RedisError, SQLAlchemyError):

                logger.exception(
                    "Outbox publisher dependency failure"
                )

                time.sleep(3)

    except KeyboardInterrupt:

        logger.info(
            "Outbox publisher stopped"
        )

    finally:

        redis_client.close()


if __name__ == "__main__":
    run_publisher()
