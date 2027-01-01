
import json

from datetime import (
    datetime,
    timedelta,
    timezone,
)
from unittest.mock import Mock
from uuid import uuid4

from backend.schemas.job import (
    JobMessage,
    JobStatus,
    JobType,
    PersistentJobResponse,
)

from backend.services.retry_job_queue import (
    DEAD_LETTER_QUEUE_KEY,
    DELAYED_QUEUE_KEY,
    RetryJobQueue,
)


def create_message():

    return JobMessage(
        job_id=uuid4(),
        job_type=JobType.INCIDENT_ANALYSIS,
        created_at=datetime.now(timezone.utc),
    )


def test_schedule_retry():

    redis_client = Mock()

    queue = RetryJobQueue(redis_client)

    message = create_message()

    retry_at = (
        datetime.now(timezone.utc)
        + timedelta(seconds=10)
    )

    queue.schedule(message, retry_at)

    redis_client.zadd.assert_called_once_with(
        DELAYED_QUEUE_KEY,
        {
            message.model_dump_json():
                retry_at.timestamp()
        },
    )


def test_get_due_messages():

    redis_client = Mock()

    queue = RetryJobQueue(redis_client)

    now = datetime.now(timezone.utc)

    redis_client.zrangebyscore.return_value = [
        "message"
    ]

    assert queue.get_due_messages(now) == [
        "message"
    ]

    redis_client.zrangebyscore.assert_called_once_with(
        DELAYED_QUEUE_KEY,
        "-inf",
        now.timestamp(),
        start=0,
        num=100,
    )


def test_remove_scheduled_message():

    redis_client = Mock()

    queue = RetryJobQueue(redis_client)

    queue.remove_scheduled("message")

    redis_client.zrem.assert_called_once_with(
        DELAYED_QUEUE_KEY,
        "message",
    )


def test_publish_dead_letter():

    redis_client = Mock()

    queue = RetryJobQueue(redis_client)

    now = datetime.now(timezone.utc)

    job = PersistentJobResponse(
        job_id=uuid4(),
        job_type=JobType.INCIDENT_ANALYSIS,
        status=JobStatus.FAILED,
        created_at=now,
        updated_at=now,
        completed_at=now,
        attempt_count=4,
        max_attempts=4,
        error="Attempts exhausted",
    )

    queue.publish_dead_letter(job)

    key, payload = (
        redis_client.lpush.call_args.args
    )

    message = json.loads(payload)

    assert key == DEAD_LETTER_QUEUE_KEY
    assert message["job_id"] == str(job.job_id)
    assert message["attempt_count"] == 4


def test_queue_counts():

    redis_client = Mock()

    redis_client.zcard.return_value = 3
    redis_client.llen.return_value = 2

    queue = RetryJobQueue(redis_client)

    assert queue.delayed_count() == 3
    assert queue.dead_letter_count() == 2
