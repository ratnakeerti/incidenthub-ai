import logging
from uuid import uuid4

from confluent_kafka import KafkaException

from backend.core.config import get_settings

from backend.core.kafka_client import (
    create_kafka_producer,
)

from backend.schemas.events import EventEnvelope

from backend.services.kafka_producer import (
    KafkaEventProducer,
    KafkaPublishError,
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

    producer = create_kafka_producer(
        settings
    )

    event_producer = KafkaEventProducer(
        producer=producer,
        topic=settings.kafka_learning_topic,
        flush_timeout_seconds=(
            settings
            .kafka_producer_flush_timeout_seconds
        ),
    )

    correlation_id = uuid4()

    events = [

        EventEnvelope(
            event_type="incident.created",
            organization_id=10,
            aggregate_type="incident",
            aggregate_id=101,
            correlation_id=correlation_id,
            payload={
                "incident_id": 101,
                "title": (
                    "Database connection failure"
                ),
                "status": "OPEN",
            },
        ),

        EventEnvelope(
            event_type="incident.updated",
            organization_id=10,
            aggregate_type="incident",
            aggregate_id=101,
            correlation_id=correlation_id,
            payload={
                "incident_id": 101,
                "status": "IN_PROGRESS",
            },
        ),

        EventEnvelope(
            event_type="incident.resolved",
            organization_id=10,
            aggregate_type="incident",
            aggregate_id=101,
            correlation_id=correlation_id,
            payload={
                "incident_id": 101,
                "status": "RESOLVED",
            },
        ),

    ]

    print("\nIncidentHub Kafka Producer Demo")

    print(
        f"Correlation ID: {correlation_id}"
    )

    try:

        for event in events:

            result = event_producer.publish(
                event
            )

            print(
                f"Published: {event.event_type} | "
                f"Key: {event.message_key} | "
                f"Partition: {result.partition} | "
                f"Offset: {result.offset}"
            )

    except (
        KafkaPublishError,
        KafkaException,
    ) as exc:

        print(f"Publication failed: {exc}")

        return 1

    print("\nAll events published successfully")

    return 0


if __name__ == "__main__":

    raise SystemExit(main())