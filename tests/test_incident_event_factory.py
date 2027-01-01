from uuid import uuid4

import pytest

from backend.models.incident import Incident

from backend.services.incident_event_factory import (
    IncidentEventFactory,
)


@pytest.fixture
def incident():

    return Incident(
        incident_id=101,
        title="Database outage",
        severity="P1",
    )


def test_snapshot(incident):

    snapshot = IncidentEventFactory.snapshot(
        incident
    )

    assert snapshot.incident_id == 101

    assert snapshot.title == "Database outage"

    assert snapshot.severity == "P1"

    assert snapshot.status == "OPEN"


def test_snapshot_preserves_previous_state(
    incident,
):

    before = IncidentEventFactory.snapshot(
        incident
    )

    incident.resolve()

    after = IncidentEventFactory.snapshot(
        incident
    )

    assert before.status == "OPEN"

    assert after.status == "RESOLVED"


def test_created_event(incident):

    correlation_id = uuid4()

    event = IncidentEventFactory.created(
        incident=IncidentEventFactory.snapshot(
            incident
        ),
        organization_id=10,
        correlation_id=correlation_id,
    )

    assert event.event_type == "incident.created"

    assert event.organization_id == 10

    assert event.aggregate_id == 101

    assert event.aggregate_type == "incident"

    assert event.correlation_id == correlation_id

    assert event.message_key == "10:101"

    assert (
        event.payload["incident"]["status"]
        == "OPEN"
    )


def test_updated_event(incident):

    before = IncidentEventFactory.snapshot(
        incident
    )

    incident.severity = "P2"

    after = IncidentEventFactory.snapshot(
        incident
    )

    event = IncidentEventFactory.updated(
        before=before,
        after=after,
        organization_id=10,
        correlation_id=uuid4(),
    )

    assert event is not None

    assert event.event_type == "incident.updated"

    assert event.payload["changed_fields"] == [
        "severity"
    ]

    assert (
        event.payload["before"]["severity"]
        == "P1"
    )

    assert (
        event.payload["after"]["severity"]
        == "P2"
    )


def test_resolved_event(incident):

    before = IncidentEventFactory.snapshot(
        incident
    )

    incident.resolve()

    after = IncidentEventFactory.snapshot(
        incident
    )

    event = IncidentEventFactory.updated(
        before=before,
        after=after,
        organization_id=10,
        correlation_id=uuid4(),
    )

    assert event is not None

    assert event.event_type == (
        "incident.resolved"
    )

    assert event.payload["changed_fields"] == [
        "status"
    ]


def test_reopened_event(incident):

    incident.resolve()

    before = IncidentEventFactory.snapshot(
        incident
    )

    incident.reopen()

    after = IncidentEventFactory.snapshot(
        incident
    )

    event = IncidentEventFactory.updated(
        before=before,
        after=after,
        organization_id=10,
        correlation_id=uuid4(),
    )

    assert event is not None

    assert event.event_type == (
        "incident.reopened"
    )


def test_deleted_event(incident):

    event = IncidentEventFactory.deleted(
        incident=IncidentEventFactory.snapshot(
            incident
        ),
        organization_id=10,
        correlation_id=uuid4(),
    )

    assert event.event_type == (
        "incident.deleted"
    )

    assert event.aggregate_id == 101

    assert (
        event.payload["incident"]["incident_id"]
        == 101
    )


def test_no_event_when_nothing_changed(
    incident,
):

    snapshot = IncidentEventFactory.snapshot(
        incident
    )

    event = IncidentEventFactory.updated(
        before=snapshot,
        after=snapshot,
        organization_id=10,
        correlation_id=uuid4(),
    )

    assert event is None


def test_multiple_fields_changed(incident):

    before = IncidentEventFactory.snapshot(
        incident
    )

    incident.title = "Updated database outage"

    incident.severity = "P2"

    incident.resolve()

    after = IncidentEventFactory.snapshot(
        incident
    )

    event = IncidentEventFactory.updated(
        before=before,
        after=after,
        organization_id=10,
        correlation_id=uuid4(),
    )

    assert event is not None

    assert event.event_type == (
        "incident.resolved"
    )

    assert event.payload["changed_fields"] == [
        "title",
        "severity",
        "status",
    ]


def test_mismatched_incident_ids(incident):

    before = IncidentEventFactory.snapshot(
        incident
    )

    after = before.model_copy(
        update={"incident_id": 999}
    )

    with pytest.raises(
        ValueError,
        match="snapshot IDs do not match",
    ):

        IncidentEventFactory.updated(
            before=before,
            after=after,
            organization_id=10,
            correlation_id=uuid4(),
        )


def test_tenant_specific_event_keys(incident):

    snapshot = IncidentEventFactory.snapshot(
        incident
    )

    first = IncidentEventFactory.created(
        incident=snapshot,
        organization_id=10,
        correlation_id=uuid4(),
    )

    second = IncidentEventFactory.created(
        incident=snapshot,
        organization_id=20,
        correlation_id=uuid4(),
    )

    assert first.message_key == "10:101"

    assert second.message_key == "20:101"