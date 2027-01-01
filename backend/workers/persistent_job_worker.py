import logging
import os
import signal

from threading import Event

from pydantic import ValidationError

from redis.exceptions import RedisError

from sqlalchemy.exc import SQLAlchemyError

from prometheus_client import start_http_server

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

from backend.observability.logging_config import (
    configure_logging,
)


logger = logging.getLogger(__name__)


def run_worker():

    configure_logging()

    shutdown_event = Event()

    def request_shutdown(signum, frame):

        shutdown_event.set()

    signal.signal(
        signal.SIGINT,
        request_shutdown,
    )

    signal.signal(
        signal.SIGTERM,
        request_shutdown,
    )

    metrics_port = int(
        os.getenv(
            "WORKER_METRICS_PORT",
            "9101",
        )
    )

    metrics_server, _ = start_http_server(
        metrics_port,
        addr=os.getenv(
            "WORKER_METRICS_HOST",
            "127.0.0.1",
        ),
    )

    redis_client = None

    try:

        redis_client = create_redis_client()

        ai_provider = create_ai_provider()

        service = PersistentJobService(
            session_factory=SessionLocal,
            redis_client=redis_client,
            ai_provider=ai_provider,
        )

        logger.info("worker_started")

        while not shutdown_event.is_set():

            try:

                item = redis_client.brpop(
                    PERSISTENT_QUEUE_KEY,
                    timeout=5,
                )

                if item is None:

                    continue

                _, payload = item

                message = (
                    JobMessage.model_validate_json(
                        payload
                    )
                )

                service.process_job(message)

            except ValidationError:

                logger.error(
                    "invalid_job_message"
                )

            except (
                RedisError,
                SQLAlchemyError,
            ):

                logger.error(
                    "worker_infrastructure_error"
                )

                shutdown_event.wait(3)

            except Exception:

                logger.exception(
                    "unexpected_worker_error"
                )

                shutdown_event.wait(1)

    finally:

        logger.info("worker_shutdown")

        if redis_client is not None:

            redis_client.close()

        metrics_server.shutdown()

        metrics_server.server_close()


if __name__ == "__main__":

    run_worker()