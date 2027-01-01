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
        timeout=timeout_seconds,
    )

    return bool(metadata.brokers)