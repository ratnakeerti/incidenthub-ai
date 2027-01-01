from unittest.mock import Mock, patch

import pytest

from confluent_kafka import KafkaError

from backend.core.config import get_settings

from backend.core.kafka_client import (
    create_kafka_producer,
)

from backend.schemas.events import EventEnvelope

from backend.services.kafka_producer import (
    KafkaEventProducer,
    KafkaPublishError,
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
def mock_producer():

    return Mock()


@pytest.fixture
def event_producer(mock_producer):

    return KafkaEventProducer(
        producer=mock_producer,
        topic="incidenthub.learning.v1",
        flush_timeout_seconds=5,
    )


def test_producer_configuration():

    settings = get_settings()

    with patch(
        "backend.core.kafka_client.Producer"
    ) as producer_class:

        producer = create_kafka_producer(
            settings
        )

        config = (
            producer_class.call_args.args[0]
        )

        assert config["acks"] == "all"

        assert config["enable.idempotence"] is True

        assert config[
            "max.in.flight.requests.per.connection"
        ] == 5

        assert config["partitioner"] == (
            "murmur2_random"
        )

        assert producer is (
            producer_class.return_value
        )


def test_publish_success(
    event,
    mock_producer,
    event_producer,
):

    message = Mock()

    message.topic.return_value = (
        "incidenthub.learning.v1"
    )

    message.partition.return_value = 1

    message.offset.return_value = 25

    def flush_side_effect(timeout):

        callback = (
            mock_producer
            .produce
            .call_args
            .kwargs["on_delivery"]
        )

        callback(None, message)

        return 0

    mock_producer.flush.side_effect = (
        flush_side_effect
    )

    result = event_producer.publish(
        event
    )

    assert result.event_id == event.event_id

    assert result.partition == 1

    assert result.offset == 25

    mock_producer.poll.assert_called_once_with(0)

    mock_producer.flush.assert_called_once_with(5)


def test_publish_uses_correct_key_and_value(
    event,
    mock_producer,
    event_producer,
):

    message = Mock()

    message.topic.return_value = (
        "incidenthub.learning.v1"
    )

    message.partition.return_value = 0

    message.offset.return_value = 1

    def flush_side_effect(timeout):

        callback = (
            mock_producer
            .produce
            .call_args
            .kwargs["on_delivery"]
        )

        callback(None, message)

        return 0

    mock_producer.flush.side_effect = (
        flush_side_effect
    )

    event_producer.publish(event)

    arguments = (
        mock_producer.produce.call_args.kwargs
    )

    assert arguments["key"] == b"10:101"

    assert arguments["value"] == (
        event.to_kafka_value()
    )

    assert arguments["headers"] == (
        event.to_kafka_headers()
    )


def test_publish_buffer_full(
    event,
    mock_producer,
    event_producer,
):

    mock_producer.produce.side_effect = (
        BufferError("Buffer full")
    )

    with pytest.raises(
        KafkaPublishError,
        match="buffer is full",
    ):

        event_producer.publish(event)

    mock_producer.flush.assert_not_called()


def test_publish_delivery_failure(
    event,
    mock_producer,
    event_producer,
):

    error = KafkaError(
        KafkaError._MSG_TIMED_OUT
    )

    def flush_side_effect(timeout):

        callback = (
            mock_producer
            .produce
            .call_args
            .kwargs["on_delivery"]
        )

        callback(error, Mock())

        return 0

    mock_producer.flush.side_effect = (
        flush_side_effect
    )

    with pytest.raises(
        KafkaPublishError,
        match="delivery failed",
    ):

        event_producer.publish(event)


def test_publish_flush_timeout(
    event,
    mock_producer,
    event_producer,
):

    mock_producer.flush.return_value = 1

    with pytest.raises(
        KafkaPublishError,
        match="delivery timed out",
    ):

        event_producer.publish(event)


def test_publish_without_confirmation(
    event,
    mock_producer,
    event_producer,
):

    mock_producer.flush.return_value = 0

    with pytest.raises(
        KafkaPublishError,
        match="not confirmed",
    ):

        event_producer.publish(event)


def test_producer_rejects_disabled_idempotence():

    settings = get_settings().model_copy(
        update={
            "kafka_producer_enable_idempotence": False,
        }
    )

    with pytest.raises(
        ValueError,
        match="idempotence",
    ):

        create_kafka_producer(settings)


def test_producer_rejects_invalid_timeout():

    settings = get_settings().model_copy(
        update={
            "kafka_producer_delivery_timeout_ms": 100,
            "kafka_producer_request_timeout_ms": 1000,
        }
    )

    with pytest.raises(
        ValueError,
        match="Delivery timeout",
    ):

        create_kafka_producer(settings)