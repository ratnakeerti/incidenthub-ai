import logging

from dataclasses import dataclass
from uuid import UUID

from confluent_kafka import (
    KafkaError,
    Message,
    Producer,
)
from backend.schemas.events import EventEnvelope
from threading import Lock

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DeliveryResult:

    event_id: UUID

    topic: str

    partition: int

    offset: int


class KafkaPublishError(RuntimeError):
    pass


class KafkaEventProducer:
    def __init__(
        self,
        producer: Producer,
        topic: str,
        flush_timeout_seconds: float = 35.0,
    ):

        self._producer = producer
        self._topic = topic
        self._flush_timeout_seconds = (
            flush_timeout_seconds
        )
        self._publish_lock = Lock()

    def publish(
        self,
        event: EventEnvelope,
    ) -> DeliveryResult:

        with self._publish_lock:

            return self._publish(event)
        
    def _publish(
        self,
        event: EventEnvelope,
    ) -> DeliveryResult:

        delivery_result: DeliveryResult | None = None
        delivery_error: KafkaError | None = None

        def on_delivery(
            error: KafkaError | None,
            message: Message,
        ) -> None:

            nonlocal delivery_result
            nonlocal delivery_error

            if error is not None:

                delivery_error = error

                logger.error(
                    "Kafka delivery failed: "
                    "event_id=%s error=%s",
                    event.event_id,
                    error,
                )

                return

            delivery_result = DeliveryResult(
                event_id=event.event_id,
                topic=message.topic(),
                partition=message.partition(),
                offset=message.offset(),
            )

            logger.info(
                "Kafka event delivered: "
                "event_id=%s topic=%s "
                "partition=%s offset=%s",
                event.event_id,
                message.topic(),
                message.partition(),
                message.offset(),
            )

        try:

            self._producer.produce(
                topic=self._topic,
                key=event.message_key.encode(
                    "utf-8"
                ),
                value=event.to_kafka_value(),
                headers=event.to_kafka_headers(),
                on_delivery=on_delivery,
            )

        except BufferError as exc:

            raise KafkaPublishError(
                "Kafka producer buffer is full"
            ) from exc

        self._producer.poll(0)

        pending_messages = self._producer.flush(
            self._flush_timeout_seconds
        )

        if delivery_error is not None:

            raise KafkaPublishError(
                f"Kafka delivery failed: "
                f"{delivery_error}"
            )

        if delivery_result is not None:

            return delivery_result

        if pending_messages > 0:

            raise KafkaPublishError(
                "Kafka delivery timed out; "
                "delivery status is unknown"
            )

        raise KafkaPublishError(
            "Kafka delivery was not confirmed"
        )