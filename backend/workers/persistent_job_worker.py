
import logging
import time

from pydantic import ValidationError
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from backend.db.session import SessionLocal
from backend.schemas.job import JobMessage
from backend.services.redis_job_queue import (
    create_redis_client,
)
from backend.services.persistent_job_service import (
    PERSISTENT_QUEUE_KEY,
    PersistentJobService,
)
from backend.services.ai.factory import (
    create_ai_provider,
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

    ai_provider = create_ai_provider()

    service = PersistentJobService(
        session_factory=SessionLocal,
        redis_client=redis_client,
        ai_provider=ai_provider,
    )

    logger.info(
        "Persistent background worker started"
    )

    try:

        while True:

            try:

                response = redis_client.brpop(
                    PERSISTENT_QUEUE_KEY,
                    timeout=5,
                )

                if response is None:
                    continue

                _, payload = response

                message = (
                    JobMessage.model_validate_json(
                        payload
                    )
                )

                logger.info(
                    "Persistent job received: %s",
                    message.job_id,
                )

                service.process_job(message)

            except ValidationError:

                logger.exception(
                    "Invalid persistent job message"
                )

            except RedisError:

                logger.exception(
                    "Redis operation failed"
                )

                time.sleep(3)

            except SQLAlchemyError:

                logger.exception(
                    "Database operation failed"
                )

                time.sleep(3)

            except Exception:

                logger.exception(
                    "Unexpected worker failure"
                )

                time.sleep(1)

    except KeyboardInterrupt:

        logger.info(
            "Worker shutdown requested"
        )

    finally:

        redis_client.close()

        logger.info(
            "Persistent background worker stopped"
        )


if __name__ == "__main__":
    run_worker()
