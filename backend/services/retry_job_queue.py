
import json

from datetime import datetime, timezone

from redis import Redis

from backend.schemas.job import (
    JobMessage,
    PersistentJobResponse,
)


DELAYED_QUEUE_KEY = (
    "incidenthub:jobs:persistent:delayed"
)

DEAD_LETTER_QUEUE_KEY = (
    "incidenthub:jobs:persistent:dead-letter"
)


class RetryJobQueue:

    def __init__(self, redis_client: Redis):
        self._redis = redis_client

    def schedule(
        self,
        message: JobMessage,
        retry_at: datetime,
    ) -> int:

        if retry_at.tzinfo is None:
            raise ValueError(
                "retry_at must be timezone-aware"
            )

        return self._redis.zadd(
            DELAYED_QUEUE_KEY,
            {
                message.model_dump_json():
                    retry_at.timestamp()
            },
        )

    def get_due_messages(
        self,
        now: datetime,
        limit: int = 100,
    ) -> list[str]:

        if now.tzinfo is None:
            raise ValueError(
                "now must be timezone-aware"
            )

        return self._redis.zrangebyscore(
            DELAYED_QUEUE_KEY,
            "-inf",
            now.timestamp(),
            start=0,
            num=limit,
        )

    def remove_scheduled(
        self,
        payload: str,
    ) -> int:

        return self._redis.zrem(
            DELAYED_QUEUE_KEY,
            payload,
        )

    def publish_dead_letter(
        self,
        job: PersistentJobResponse,
    ) -> int:

        payload = {
            "job_id": str(job.job_id),
            "job_type": job.job_type.value,
            "attempt_count": job.attempt_count,
            "max_attempts": job.max_attempts,
            "error": job.error,
            "failed_at": datetime.now(
                timezone.utc
            ).isoformat(),
        }

        return self._redis.lpush(
            DEAD_LETTER_QUEUE_KEY,
            json.dumps(payload),
        )

    def delayed_count(self) -> int:

        return self._redis.zcard(
            DELAYED_QUEUE_KEY
        )

    def dead_letter_count(self) -> int:

        return self._redis.llen(
            DEAD_LETTER_QUEUE_KEY
        )
