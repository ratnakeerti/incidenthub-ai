import sys

from confluent_kafka import KafkaException

from backend.core.config import get_settings
from backend.core.kafka_client import (
    create_kafka_admin_client,
)

def main() -> int:

    settings = get_settings()

    print("IncidentHub AI - Kafka Smoke Test")
    print("-" * 45)

    print(
        "Bootstrap servers:",
        settings.kafka_bootstrap_servers,
    )

    try:

        admin_client = (
            create_kafka_admin_client(settings)
        )

        metadata = admin_client.list_topics(
            timeout=(
                settings
                .kafka_metadata_timeout_seconds
            ),
        )

        if not metadata.brokers:

            print("FAILED: No Kafka brokers found")
            return 1

        print("\nKafka connection successful")

        print("\nAvailable brokers:")

        for broker_id, broker in sorted(
            metadata.brokers.items()
        ):

            print(
                f"Broker {broker_id}: "
                f"{broker.host}:{broker.port}"
            )

        print("\nAvailable topics:")

        for topic_name in sorted(
            metadata.topics
        ):

            print(f"- {topic_name}")

        topic = metadata.topics.get(
            settings.kafka_learning_topic
        )

        if topic is None or topic.error is not None:

            print(
                "\nFAILED: Learning topic "
                "is unavailable"
            )

            return 1

        print(
            "\nLearning topic:",
            settings.kafka_learning_topic,
        )

        print(
            "Partitions:",
            len(topic.partitions),
        )

        print("\nKafka smoke test PASSED")

        return 0

    except KafkaException as exc:

        print(
            f"\nKafka smoke test FAILED: {exc}",
            file=sys.stderr,
        )

        return 1

if __name__ == "__main__":

    raise SystemExit(main())