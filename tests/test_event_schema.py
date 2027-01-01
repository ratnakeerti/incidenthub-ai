import json

from uuid import uuid4

import pytest

from pydantic import ValidationError

from backend.schemas.events import EventEnvelope


def create_event(**overrides):

    data = {
        "event_type": "incident.created",
        "organization_id": 10,
        "aggregate_type": "incident",
        "aggregate_id": 101,
        "payload": {
            "status": "OPEN",
        },
    }

    data.update(overrides)

    return EventEnvelope(**data)


def test_event_id_is_unique():

    first = create_event()

    second = create_event()

    assert first.event_id != second.event_id


def test_event_message_key():

    event = create_event()

    assert event.message_key == "10:101"


def test_tenant_specific_message_key():

    first = create_event(
        organization_id=10
    )

    second = create_event(
        organization_id=20
    )

    assert first.message_key == "10:101"

    assert second.message_key == "20:101"


def test_event_serialization():

    event = create_event()

    data = json.loads(
        event.to_kafka_value()
    )

    assert data["event_id"] == str(
        event.event_id
    )

    assert data["event_type"] == (
        "incident.created"
    )

    assert data["organization_id"] == 10

    assert data["schema_version"] == 1

    assert data["payload"]["status"] == "OPEN"


def test_event_headers():

    event = create_event()

    headers = dict(
        event.to_kafka_headers()
    )

    assert headers["event_type"] == (
        b"incident.created"
    )

    assert headers["schema_version"] == b"1"

    assert headers["organization_id"] == b"10"


def test_shared_correlation_id():

    correlation_id = uuid4()

    first = create_event(
        correlation_id=correlation_id
    )

    second = create_event(
        event_type="incident.updated",
        correlation_id=correlation_id,
    )

    assert (
        first.correlation_id
        == second.correlation_id
    )

    assert first.event_id != second.event_id


def test_invalid_organization_id():

    with pytest.raises(ValidationError):

        create_event(
            organization_id=0
        )


def test_invalid_schema_version():

    with pytest.raises(ValidationError):

        create_event(
            schema_version=0
        )


def test_event_timestamp_is_timezone_aware():

    event = create_event()

    assert event.occurred_at.utcoffset() is not None


def test_event_fields_cannot_be_reassigned():

    event = create_event()

    with pytest.raises(ValidationError):

        event.organization_id = 20