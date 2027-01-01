
from datetime import datetime, timezone
from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.schemas.job import (
    JobMessage,
    JobType,
)
from backend.services.redis_job_queue import (
    QUEUE_KEY,
    RedisJobQueue,
)


def create_message():
    return JobMessage(
        job_id=uuid4(),
        job_type=JobType.INCIDENT_ANALYSIS,
        created_at=datetime.now(timezone.utc),
    )


def test_enqueue_job():
    redis_client = Mock()
    redis_client.lpush.return_value = 1

    queue = RedisJobQueue(redis_client)
    message = create_message()

    result = queue.enqueue(message)

    assert result == 1

    redis_client.lpush.assert_called_once_with(
        QUEUE_KEY,
        message.model_dump_json(),
    )


def test_dequeue_job():
    redis_client = Mock()
    message = create_message()

    redis_client.brpop.return_value = (
        QUEUE_KEY,
        message.model_dump_json(),
    )

    queue = RedisJobQueue(redis_client)

    result = queue.dequeue(timeout=5)

    assert result == message

    redis_client.brpop.assert_called_once_with(
        QUEUE_KEY,
        timeout=5,
    )


def test_dequeue_empty_queue():
    redis_client = Mock()
    redis_client.brpop.return_value = None

    queue = RedisJobQueue(redis_client)

    assert queue.dequeue() is None


def test_queue_size():
    redis_client = Mock()
    redis_client.llen.return_value = 5

    queue = RedisJobQueue(redis_client)

    assert queue.size() == 5

    redis_client.llen.assert_called_once_with(
        QUEUE_KEY
    )


def test_invalid_job_message():
    redis_client = Mock()

    redis_client.brpop.return_value = (
        QUEUE_KEY,
        "invalid-json",
    )

    queue = RedisJobQueue(redis_client)

    with pytest.raises(ValidationError):
        queue.dequeue()
