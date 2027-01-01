from unittest.mock import Mock, patch

import pytest

from confluent_kafka import (
    KafkaError,
    KafkaException,
    TopicPartition,
)

from backend.core.config import get_settings

from backend.core.kafka_client import (
    create_kafka_consumer,
)

from backend.schemas.events import EventEnvelope

from backend.services.kafka_consumer import (
    KafkaEventConsumer,
    KafkaConsumeError,
    EventProcessingError,
)


@pytest.fixture
def event():

    return EventEnvelope(
        event_type="incident.created",
        organization_id=10,
        aggregate_type="incident",
        aggregate_id=101,
        payload={
            "status": "OPEN",
        },
    )


@pytest.fixture
def message(event):

    message = Mock()

    message.error.return_value = None

    message.value.return_value = (
        event.to_kafka_value()
    )

    message.key.return_value = (
        event.message_key.encode("utf-8")
    )

    message.topic.return_value = (
        "incidenthub.consumer-learning.v1"
    )

    message.partition.return_value = 1

    message.offset.return_value = 25

    return message


@pytest.fixture
def mock_consumer(message):

    consumer = Mock()

    consumer.poll.return_value = message

    consumer.commit.return_value = [
        TopicPartition(
            "incidenthub.consumer-learning.v1",
            1,
            26,
        )
    ]

    return consumer


@pytest.fixture
def handler():

    return Mock()


@pytest.fixture
def event_consumer(
    mock_consumer,
    handler,
):

    return KafkaEventConsumer(
        consumer=mock_consumer,
        topics=[
            "incidenthub.consumer-learning.v1"
        ],
        handler=handler,
        poll_timeout_seconds=1.0,
    )


def test_consumer_configuration():

    settings = get_settings()

    with patch(
        "backend.core.kafka_client.Consumer"
    ) as consumer_class:

        result = create_kafka_consumer(
            settings=settings,
            group_id="incidenthub-test-group",
        )

        config = (
            consumer_class.call_args.args[0]
        )

        assert config["group.id"] == (
            "incidenthub-test-group"
        )

        assert config[
            "enable.auto.commit"
        ] is False

        assert config[
            "enable.auto.offset.store"
        ] is False

        assert config[
            "partition.assignment.strategy"
        ] == "cooperative-sticky"

        assert result is (
            consumer_class.return_value
        )


def test_invalid_heartbeat_configuration():

    settings = get_settings().model_copy(
        update={
            "kafka_consumer_heartbeat_interval_ms": 5000,
            "kafka_consumer_session_timeout_ms": 3000,
        }
    )

    with pytest.raises(
        ValueError,
        match="Heartbeat interval",
    ):

        create_kafka_consumer(settings)


def test_consume_success(
    event,
    message,
    mock_consumer,
    handler,
    event_consumer,
):

    result = event_consumer.consume_once()

    assert result is True

    handler.handle.assert_called_once_with(
        event
    )

    mock_consumer.commit.assert_called_once_with(
        message=message,
        asynchronous=False,
    )


def test_poll_timeout(
    mock_consumer,
    handler,
    event_consumer,
):

    mock_consumer.poll.return_value = None

    result = event_consumer.consume_once()

    assert result is False

    handler.handle.assert_not_called()

    mock_consumer.commit.assert_not_called()


def test_partition_eof(
    message,
    mock_consumer,
    handler,
    event_consumer,
):

    message.error.return_value = KafkaError(
        KafkaError._PARTITION_EOF
    )

    assert (
        event_consumer.consume_once()
        is False
    )

    handler.handle.assert_not_called()

    mock_consumer.commit.assert_not_called()


def test_invalid_json(
    message,
    mock_consumer,
    handler,
    event_consumer,
):

    message.value.return_value = b"invalid-json"

    with pytest.raises(
        EventProcessingError,
        match="Invalid Kafka event envelope",
    ):

        event_consumer.consume_once()

    handler.handle.assert_not_called()

    mock_consumer.commit.assert_not_called()


def test_empty_event_value(
    message,
    mock_consumer,
    event_consumer,
):

    message.value.return_value = None

    with pytest.raises(
        EventProcessingError,
        match="event value is empty",
    ):

        event_consumer.consume_once()

    mock_consumer.commit.assert_not_called()


def test_invalid_message_key(
    message,
    mock_consumer,
    handler,
    event_consumer,
):

    message.key.return_value = b"20:999"

    with pytest.raises(
        EventProcessingError,
        match="message key does not match",
    ):

        event_consumer.consume_once()

    handler.handle.assert_not_called()

    mock_consumer.commit.assert_not_called()


def test_unsupported_schema_version(
    event,
    message,
    mock_consumer,
    event_consumer,
):

    unsupported_event = event.model_copy(
        update={
            "schema_version": 2
        }
    )

    message.value.return_value = (
        unsupported_event.to_kafka_value()
    )

    with pytest.raises(
        EventProcessingError,
        match="Unsupported event schema version",
    ):

        event_consumer.consume_once()

    mock_consumer.commit.assert_not_called()


def test_handler_failure_does_not_commit(
    mock_consumer,
    handler,
    event_consumer,
):

    handler.handle.side_effect = RuntimeError(
        "Database unavailable"
    )

    with pytest.raises(
        EventProcessingError,
        match="Event processing failed",
    ):

        event_consumer.consume_once()

    mock_consumer.commit.assert_not_called()


def test_commit_failure(
    mock_consumer,
    handler,
    event_consumer,
):

    mock_consumer.commit.side_effect = (
        KafkaException(
            KafkaError(
                KafkaError._TIMED_OUT
            )
        )
    )

    with pytest.raises(
        KafkaConsumeError,
        match="offset commit failed",
    ):

        event_consumer.consume_once()

    handler.handle.assert_called_once()


def test_commit_without_confirmation(
    mock_consumer,
    event_consumer,
):

    mock_consumer.commit.return_value = None

    with pytest.raises(
        KafkaConsumeError,
        match="was not confirmed",
    ):

        event_consumer.consume_once()


def test_partition_commit_error(
    mock_consumer,
    event_consumer,
):

    partition = Mock()

    partition.error = KafkaError(
        KafkaError._TIMED_OUT
    )

    mock_consumer.commit.return_value = [
        partition
    ]

    with pytest.raises(
        KafkaConsumeError,
        match="Partition offset commit failed",
    ):

        event_consumer.consume_once()


def test_broker_error(
    message,
    mock_consumer,
    event_consumer,
):

    message.error.return_value = KafkaError(
        KafkaError._TRANSPORT
    )

    with pytest.raises(
        KafkaConsumeError,
        match="Kafka consumer error",
    ):

        event_consumer.consume_once()

    mock_consumer.commit.assert_not_called()


def test_processing_occurs_before_commit(
    mock_consumer,
    handler,
    event_consumer,
):

    execution_order = []

    def handle_event(event):

        execution_order.append("process")

    def commit_offset(**kwargs):

        execution_order.append("commit")

        return [
            TopicPartition(
                "incidenthub.consumer-learning.v1",
                1,
                26,
            )
        ]

    handler.handle.side_effect = handle_event

    mock_consumer.commit.side_effect = (
        commit_offset
    )

    event_consumer.consume_once()

    assert execution_order == [
        "process",
        "commit",
    ]


def test_graceful_shutdown(
    mock_consumer,
    event_consumer,
):

    event_consumer.stop()

    event_consumer.run()

    mock_consumer.subscribe.assert_called_once()

    mock_consumer.poll.assert_not_called()

    mock_consumer.close.assert_called_once()


def test_consumer_closes_on_processing_failure(
    mock_consumer,
    handler,
    event_consumer,
):

    handler.handle.side_effect = RuntimeError(
        "Processing failed"
    )

    with pytest.raises(EventProcessingError):

        event_consumer.run()

    mock_consumer.close.assert_called_once()

    mock_consumer.commit.assert_not_called()