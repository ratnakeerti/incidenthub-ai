from confluent_kafka import Producer, Consumer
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

def create_kafka_consumer(
    settings: Settings | None = None,
    group_id: str | None = None,
) -> Consumer:

    settings = (
        settings
        if settings is not None
        else get_settings()
    )
    if (
        settings.kafka_consumer_heartbeat_interval_ms
        >= settings.kafka_consumer_session_timeout_ms
    ):
        raise ValueError(
            "Heartbeat interval must be less "
            "than session timeout"
        )
    config = {
        "bootstrap.servers": (
            settings.kafka_bootstrap_servers
        ),
        "client.id": (
            f"{settings.kafka_client_id}-consumer"
        ),
        "group.id": (
            group_id
            or settings.kafka_consumer_group_id
        ),
        "auto.offset.reset": (
            settings.kafka_consumer_auto_offset_reset
        ),
        "enable.auto.commit": False,
        "enable.auto.offset.store": False,
        "session.timeout.ms": (
            settings.kafka_consumer_session_timeout_ms
        ),
        "heartbeat.interval.ms": (
            settings.kafka_consumer_heartbeat_interval_ms
        ),
        "max.poll.interval.ms": (
            settings.kafka_consumer_max_poll_interval_ms
        ),
        "partition.assignment.strategy": (
            "cooperative-sticky"
        ),
        "allow.auto.create.topics": False,
    }
    return Consumer(config)