from confluent_kafka import Producer
from confluent_kafka.admin import AdminClient

from backend.core.config import (
    Settings,
    get_settings,
)


def create_kafka_admin_client(
    settings: Settings | None = None,
) -> AdminClient:

    settings = (
        settings
        if settings is not None
        else get_settings()
    )

    config = {
        "bootstrap.servers": (
            settings.kafka_bootstrap_servers
        ),
        "client.id": (
            settings.kafka_client_id
        ),
    }

    return AdminClient(config)


def check_kafka_connection(
    admin_client: AdminClient,
    timeout_seconds: float = 5.0,
) -> bool:

    metadata = admin_client.list_topics(
        timeout=timeout_seconds
    )

    return bool(metadata.brokers)


def create_kafka_producer(
    settings: Settings | None = None,
) -> Producer:

    settings = (
        settings
        if settings is not None
        else get_settings()
    )

    if not settings.kafka_producer_enable_idempotence:

        raise ValueError(
            "Kafka producer idempotence "
            "must be enabled"
        )

    if (
        settings.kafka_producer_delivery_timeout_ms
        <
        settings.kafka_producer_request_timeout_ms
        + settings.kafka_producer_linger_ms
    ):

        raise ValueError(
            "Delivery timeout must be at least "
            "request timeout plus linger time"
        )

    config = {
        "bootstrap.servers": (
            settings.kafka_bootstrap_servers
        ),
        "client.id": (
            f"{settings.kafka_client_id}-producer"
        ),
        "acks": (
            settings.kafka_producer_acks
        ),
        "enable.idempotence": (
            settings
            .kafka_producer_enable_idempotence
        ),
        "compression.type": (
            settings
            .kafka_producer_compression_type
        ),
        "linger.ms": (
            settings.kafka_producer_linger_ms
        ),
        "batch.size": (
            settings.kafka_producer_batch_size
        ),
        "delivery.timeout.ms": (
            settings
            .kafka_producer_delivery_timeout_ms
        ),
        "request.timeout.ms": (
            settings
            .kafka_producer_request_timeout_ms
        ),
        "max.in.flight.requests.per.connection": 5,
        "partitioner": "murmur2_random",
    }

    return Producer(config)