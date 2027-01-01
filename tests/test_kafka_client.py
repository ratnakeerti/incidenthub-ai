from unittest.mock import Mock, patch

import pytest

from confluent_kafka import (
    KafkaError,
    KafkaException,
)

from backend.core.config import get_settings

from backend.core.kafka_client import (
    create_kafka_admin_client,
    check_kafka_connection,
)

def test_create_kafka_admin_client():

    settings = get_settings().model_copy(
        update={
            "kafka_bootstrap_servers": (
                "localhost:9092"
            ),
            "kafka_client_id": (
                "incidenthub-test"
            ),
        }
    )

    with patch(
        "backend.core.kafka_client.AdminClient"
    ) as mock_admin_client:

        client = create_kafka_admin_client(
            settings
        )

        mock_admin_client.assert_called_once_with(
            {
                "bootstrap.servers": (
                    "localhost:9092"
                ),
                "client.id": (
                    "incidenthub-test"
                ),
            }
        )

        assert (
            client
            is mock_admin_client.return_value
        )

def test_kafka_connection_success():

    admin_client = Mock()

    metadata = Mock()

    metadata.brokers = {
        1: Mock()
    }

    admin_client.list_topics.return_value = (
        metadata
    )

    result = check_kafka_connection(
        admin_client,
        timeout_seconds=5.0,
    )

    assert result is True

    admin_client.list_topics.assert_called_once_with(
        timeout=5.0
    )

def test_kafka_connection_no_brokers():

    admin_client = Mock()

    metadata = Mock()

    metadata.brokers = {}

    admin_client.list_topics.return_value = (
        metadata
    )

    result = check_kafka_connection(
        admin_client
    )

    assert result is False

def test_kafka_connection_failure():

    admin_client = Mock()

    admin_client.list_topics.side_effect = (
        KafkaException(
            KafkaError(
                KafkaError._TIMED_OUT
            )
        )
    )

    with pytest.raises(KafkaException):

        check_kafka_connection(
            admin_client,
            timeout_seconds=1.0,
        )

def test_kafka_connection_custom_timeout():

    admin_client = Mock()

    metadata = Mock()

    metadata.brokers = {
        1: Mock()
    }

    admin_client.list_topics.return_value = (
        metadata
    )

    check_kafka_connection(
        admin_client,
        timeout_seconds=2.5,
    )

    admin_client.list_topics.assert_called_once_with(
        timeout=2.5
    )