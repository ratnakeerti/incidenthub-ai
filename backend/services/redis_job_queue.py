
import os

from redis import Redis

from backend.schemas.job import JobMessage


QUEUE_KEY = "incidenthub:jobs:pending"


def create_redis_client() -> Redis:
    redis_url = os.getenv(
        "REDIS_URL",
        "redis://localhost:6379/0",
    )

    return Redis.from_url(
        redis_url,
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=10,
    )


class RedisJobQueue:

    def __init__(self, redis_client: Redis):
        self._redis = redis_client

    def enqueue(self, message: JobMessage) -> int:
        payload = message.model_dump_json()

        return self._redis.lpush(
            QUEUE_KEY,
            payload,
        )

    def dequeue(
        self,
        timeout: int = 5,
    ) -> JobMessage | None:

        response = self._redis.brpop(
            QUEUE_KEY,
            timeout=timeout,
        )

        if response is None:
            return None

        _, payload = response

        return JobMessage.model_validate_json(
            payload
        )

    def size(self) -> int:
        return self._redis.llen(QUEUE_KEY)
