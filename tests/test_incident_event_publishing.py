from unittest.mock import Mock
from uuid import uuid4

import pytest

from backend.models.incident import Incident

from backend.core.exceptions import (
    IncidentNotFoundError,
    DuplicateIncidentError,
)

from backend.services.incident_service import (
    IncidentService,
)


@pytest.fixture
def publisher():

    return Mock()


@pytest.fixture
def event_service(
    repository,
    notifier,
    ai_provider,
    unit_of_work,
    publisher,
):

    return IncidentService(
        repository=repository,
        notifier=notifier,
        ai_provider=ai_provider,
        unit_of_work=unit_of_work,
        event_publisher=publisher,
    )


@pytest.fixture
def incident():

    return Incident(
        incident_id=101,
        title="Database outage",
        severity="P2",
    )


def test_create_publishes_event(
    event_service,
    incident,
    publisher,
    repository,
):

    correlation_id = uuid4()

    event_service.create_incident(
        incident,
        correlation_id=correlation_id,
    )

    publisher.publish.assert_called_once()

    event = (
        publisher.publish.call_args.args[0]
    )

    assert event.event_type == (
        "incident.created"
    )

    assert event.organization_id == (
        repository.organization_id
    )

    assert event.correlation_id == correlation_id

    assert event.aggregate_id == 101


def test_commit_occurs_before_publication(
    event_service,
    incident,
    publisher,
    unit_of_work,
):

    execution_order = []

    unit_of_work.commit.side_effect = (
        lambda: execution_order.append("commit")
    )

    publisher.publish.side_effect = (
        lambda event: execution_order.append(
            "publish"
        )
    )

    event_service.create_incident(incident)

    assert execution_order == [
        "commit",
        "publish",
    ]


def test_commit_failure_does_not_publish(
    event_service,
    incident,
    publisher,
    unit_of_work,
):

    unit_of_work.commit.side_effect = (
        RuntimeError("Database unavailable")
    )

    with pytest.raises(RuntimeError):

        event_service.create_incident(incident)

    publisher.publish.assert_not_called()

    unit_of_work.rollback.assert_called_once()


def test_duplicate_incident_does_not_publish(
    event_service,
    incident,
    publisher,
):

    event_service.create_incident(incident)

    publisher.reset_mock()

    with pytest.raises(DuplicateIncidentError):

        event_service.create_incident(incident)

    publisher.publish.assert_not_called()


def test_publication_failure_preserves_response(
    event_service,
    incident,
    publisher,
    unit_of_work,
    repository,
):

    publisher.publish.side_effect = (
        RuntimeError("Kafka unavailable")
    )

    result = event_service.create_incident(
        incident
    )

    assert result["summary"] == (
        "Mock incident analysis"
    )

    assert repository.get_by_id(101) is not None

    unit_of_work.commit.assert_called_once()

    unit_of_work.rollback.assert_not_called()


def test_update_publishes_event(
    event_service,
    incident,
    publisher,
):

    event_service.create_incident(incident)

    publisher.reset_mock()

    event_service.update_incident(
        101,
        {"severity": "P3"},
    )

    publisher.publish.assert_called_once()

    event = (
        publisher.publish.call_args.args[0]
    )

    assert event.event_type == (
        "incident.updated"
    )

    assert event.payload["changed_fields"] == [
        "severity"
    ]


def test_resolve_publishes_event(
    event_service,
    incident,
    publisher,
):

    event_service.create_incident(incident)

    publisher.reset_mock()

    event_service.update_incident(
        101,
        {"status": "RESOLVED"},
    )

    event = (
        publisher.publish.call_args.args[0]
    )

    assert event.event_type == (
        "incident.resolved"
    )


def test_reopen_publishes_event(
    event_service,
    incident,
    publisher,
):

    event_service.create_incident(incident)

    event_service.update_incident(
        101,
        {"status": "RESOLVED"},
    )

    publisher.reset_mock()

    event_service.update_incident(
        101,
        {"status": "OPEN"},
    )

    event = (
        publisher.publish.call_args.args[0]
    )

    assert event.event_type == (
        "incident.reopened"
    )


def test_noop_update_does_not_publish(
    event_service,
    incident,
    publisher,
):

    event_service.create_incident(incident)

    publisher.reset_mock()

    event_service.update_incident(
        101,
        {"severity": "P2"},
    )

    publisher.publish.assert_not_called()


def test_delete_publishes_event(
    event_service,
    incident,
    publisher,
    repository,
):

    event_service.create_incident(incident)

    publisher.reset_mock()

    event_service.delete_incident(101)

    publisher.publish.assert_called_once()

    event = (
        publisher.publish.call_args.args[0]
    )

    assert event.event_type == (
        "incident.deleted"
    )

    assert repository.get_by_id(101) is None


def test_delete_missing_incident_does_not_publish(
    event_service,
    publisher,
):

    with pytest.raises(IncidentNotFoundError):

        event_service.delete_incident(999)

    publisher.publish.assert_not_called()


def test_existing_service_without_publisher(
    service,
    incident,
):

    result = service.create_incident(
        incident
    )

    assert result["summary"] == (
        "Mock incident analysis"
    )


def test_update_commit_failure_does_not_publish(
    event_service,
    incident,
    publisher,
    unit_of_work,
):

    event_service.create_incident(incident)

    publisher.reset_mock()

    unit_of_work.commit.side_effect = (
        RuntimeError("Commit failed")
    )

    with pytest.raises(RuntimeError):

        event_service.update_incident(
            101,
            {"severity": "P3"},
        )

    publisher.publish.assert_not_called()


def test_delete_commit_failure_does_not_publish(
    event_service,
    incident,
    publisher,
    unit_of_work,
):

    event_service.create_incident(incident)

    publisher.reset_mock()

    unit_of_work.commit.side_effect = (
        RuntimeError("Commit failed")
    )

    with pytest.raises(RuntimeError):

        event_service.delete_incident(101)

    publisher.publish.assert_not_called()