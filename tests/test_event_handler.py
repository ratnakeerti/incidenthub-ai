import logging

from backend.schemas.events import EventEnvelope

from backend.services.event_handler import (
    LoggingEventHandler,
)


def test_logging_event_handler(caplog):

    event = EventEnvelope(
        event_type="incident.created",
        organization_id=10,
        aggregate_type="incident",
        aggregate_id=101,
    )

    handler = LoggingEventHandler()

    with caplog.at_level(logging.INFO):

        handler.handle(event)

    assert "Event processed" in caplog.text

    assert str(event.event_id) in caplog.text

    assert "incident.created" in caplog.text

    assert "organization_id=10" in caplog.text


def test_handler_does_not_log_sensitive_payload(
    caplog,
):

    event = EventEnvelope(
        event_type="incident.created",
        organization_id=10,
        aggregate_type="incident",
        aggregate_id=101,
        payload={
            "description": "confidential-test-value"
        },
    )

    handler = LoggingEventHandler()

    with caplog.at_level(logging.INFO):

        handler.handle(event)

    assert (
        "confidential-test-value"
        not in caplog.text
    )