
import logging
import time

from pydantic import ValidationError
from redis.exceptions import RedisError

from backend.services.redis_job_queue import (
    RedisJobQueue,
    create_redis_client,
)
from backend.services.redis_job_service import (
    RedisJobService,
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


def run_worker() -> None:
    redis_client = create_redis_client()

    queue = RedisJobQueue(redis_client)
    service = RedisJobService(redis_client)

    logger.info("Background worker started")

    try:
        while True:
            try:
                message = queue.dequeue(timeout=5)

                if message is None:
                    continue

                logger.info(
                    "Job received: %s",
                    message.job_id,
                )

                service.process_job(message)

            except ValidationError:
                logger.exception(
                    "Invalid job message received"
                )

            except RedisError:
                logger.exception(
                    "Redis operation failed"
                )

                time.sleep(3)

            except Exception:
                logger.exception(
                    "Unexpected worker error"
                )

                time.sleep(1)

    except KeyboardInterrupt:
        logger.info(
            "Worker shutdown requested"
        )

    finally:
        redis_client.close()

        logger.info(
            "Background worker stopped"
        )


if __name__ == "__main__":
    run_worker()
