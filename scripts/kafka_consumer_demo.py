import logging
import signal

from confluent_kafka import KafkaException

from backend.core.config import get_settings

from backend.core.kafka_client import (
    create_kafka_consumer,
)

from backend.services.event_handler import (
    LoggingEventHandler,
)

from backend.services.kafka_consumer import (
    KafkaEventConsumer,
    KafkaConsumeError,
)


logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s "
        "%(levelname)s "
        "%(message)s"
    ),
)


def main() -> int:

    settings = get_settings()

    consumer = create_kafka_consumer(
        settings=settings
    )

    handler = LoggingEventHandler()

    event_consumer = KafkaEventConsumer(
        consumer=consumer,
        topics=[
            settings.kafka_learning_topic
        ],
        handler=handler,
        poll_timeout_seconds=(
            settings
            .kafka_consumer_poll_timeout_seconds
        ),
    )

    def shutdown_handler(
        signum,
        frame,
    ):

        event_consumer.stop()

    signal.signal(
        signal.SIGINT,
        shutdown_handler,
    )

    signal.signal(
        signal.SIGTERM,
        shutdown_handler,
    )

    print("\nIncidentHub Kafka Consumer Demo")

    print(
        "Consumer group:",
        settings.kafka_consumer_group_id,
    )

    print(
        "Topic:",
        settings.kafka_learning_topic,
    )

    print("Press Ctrl+C to stop.\n")

    try:

        event_consumer.run()

    except (
        KafkaConsumeError,
        KafkaException,
    ) as exc:

        logging.error(
            "Consumer terminated: %s",
            exc,
        )

        return 1

    return 0


if __name__ == "__main__":

    raise SystemExit(main())