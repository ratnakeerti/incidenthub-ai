from unittest.mock import MagicMock, patch

from uuid import uuid4

import pytest

from backend.services.job_heartbeat import (
    JobHeartbeat,
)

@pytest.fixture
def heartbeat():

    session_factory = MagicMock()

    return JobHeartbeat(
        session_factory=session_factory,
        job_id=uuid4(),
        execution_token="test-token",
        interval_seconds=15,
        lease_seconds=60,
    )

def test_heartbeat_success(heartbeat):

    with patch(
        "backend.services.job_heartbeat."
        "BackgroundJobRepository"
    ) as repository:

        repository.return_value.renew_lease.return_value = True

        assert heartbeat.renew_once()

        assert not heartbeat.ownership_lost

def test_heartbeat_ownership_lost(heartbeat):

    with patch(
        "backend.services.job_heartbeat."
        "BackgroundJobRepository"
    ) as repository:

        repository.return_value.renew_lease.return_value = False

        assert not heartbeat.renew_once()

        assert heartbeat.ownership_lost

def test_invalid_heartbeat_interval():

    with pytest.raises(ValueError):

        JobHeartbeat(
            session_factory=MagicMock(),
            job_id=uuid4(),
            execution_token="test-token",
            interval_seconds=60,
            lease_seconds=60,
        )

def test_heartbeat_context_manager(heartbeat):

    with patch.object(
        heartbeat,
        "start",
    ) as start:

        with patch.object(
            heartbeat,
            "stop",
        ) as stop:

            with heartbeat:

                start.assert_called_once()

            stop.assert_called_once()

def test_heartbeat_stops_on_exception(heartbeat):

    with patch.object(
        heartbeat,
        "start",
    ):

        with patch.object(
            heartbeat,
            "stop",
        ) as stop:

            with pytest.raises(RuntimeError):

                with heartbeat:

                    raise RuntimeError(
                        "Execution failed"
                    )

            stop.assert_called_once()