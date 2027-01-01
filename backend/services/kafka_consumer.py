import logging

from threading import Event

from confluent_kafka import (
    Consumer,
    KafkaError,
    KafkaException,
)

from pydantic import ValidationError

from backend.schemas.events import EventEnvelope

from backend.services.event_handler import (
    EventHandler,
)


logger = logging.getLogger(__name__)


class KafkaConsumeError(RuntimeError):

    pass


class EventProcessingError(KafkaConsumeError):

    pass


class KafkaEventConsumer:

    def __init__(
        self,
        consumer: Consumer,
        topics: list[str],
        handler: EventHandler,
        poll_timeout_seconds: float = 1.0,
    ):

        self._consumer = consumer

        self._topics = topics

        self._handler = handler

        self._poll_timeout_seconds = (
            poll_timeout_seconds
        )

        self._stop_event = Event()

    def stop(self) -> None:

        logger.info(
            "Kafka consumer shutdown requested"
        )

        self._stop_event.set()

    def _on_assign(
        self,
        consumer,
        partitions,
    ) -> None:

        logger.info(
            "Partitions assigned: %s",
            partitions,
        )

    def _on_revoke(
        self,
        consumer,
        partitions,
    ) -> None:

        logger.info(
            "Partitions revoked: %s",
            partitions,
        )

    def _on_lost(
        self,
        consumer,
        partitions,
    ) -> None:

        logger.warning(
            "Partitions lost: %s",
            partitions,
        )

    def consume_once(self) -> bool:

        message = self._consumer.poll(
            self._poll_timeout_seconds
        )

        if message is None:

            return False

        if message.error() is not None:

            if (
                message.error().code()
                == KafkaError._PARTITION_EOF
            ):

                return False

            raise KafkaConsumeError(
                f"Kafka consumer error: "
                f"{message.error()}"
            )

        raw_value = message.value()

        if raw_value is None:

            raise EventProcessingError(
                "Kafka event value is empty"
            )

        try:

            event = (
                EventEnvelope.model_validate_json(
                    raw_value
                )
            )

        except ValidationError as exc:

            raise EventProcessingError(
                "Invalid Kafka event envelope"
            ) from exc

        if event.schema_version != 1:

            raise EventProcessingError(
                "Unsupported event schema version: "
                f"{event.schema_version}"
            )

        expected_key = event.message_key.encode(
            "utf-8"
        )

        if message.key() != expected_key:

            raise EventProcessingError(
                "Kafka message key does not match "
                "the event aggregate identity"
            )

        try:

            self._handler.handle(event)

        except Exception as exc:

            raise EventProcessingError(
                "Event processing failed: "
                f"event_id={event.event_id}"
            ) from exc

        try:

            committed_partitions = (
                self._consumer.commit(
                    message=message,
                    asynchronous=False,
                )
            )

        except KafkaException as exc:

            raise KafkaConsumeError(
                "Kafka offset commit failed"
            ) from exc

        if not committed_partitions:

            raise KafkaConsumeError(
                "Kafka offset commit "
                "was not confirmed"
            )

        for partition in committed_partitions:

            if partition.error is not None:

                raise KafkaConsumeError(
                    "Partition offset commit failed: "
                    f"{partition.error}"
                )

        logger.info(
            "Kafka offset committed: "
            "topic=%s partition=%s "
            "processed_offset=%s",
            message.topic(),
            message.partition(),
            message.offset(),
        )

        return True

    def run(self) -> None:

        try:

            self._consumer.subscribe(
                self._topics,
                on_assign=self._on_assign,
                on_revoke=self._on_revoke,
                on_lost=self._on_lost,
            )

            logger.info(
                "Kafka consumer started: topics=%s",
                self._topics,
            )

            while not self._stop_event.is_set():

                self.consume_once()

        finally:

            self._consumer.close()

            logger.info(
                "Kafka consumer closed"
            )