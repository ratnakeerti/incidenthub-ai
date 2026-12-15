
import pytest

from backend.models.incident import Incident
from backend.core.exceptions import (
    IncidentNotFoundError,
    DuplicateIncidentError
)


def test_critical_incident_notification(
    service, repository, notifier, ai_provider
):

    incident = Incident(
        1, "Database outage", "P1"
    )

    service.create_incident(incident)

    assert repository.get_by_id(1) == incident

    notifier.send.assert_called_once_with(
        "Critical incident: Database outage"
    )

    ai_provider.analyze.assert_called_once_with(
        incident.get_details()
    )


def test_noncritical_incident_notification(
    service, notifier
):

    incident = Incident(
        1, "API response delay", "P2"
    )

    service.create_incident(incident)

    notifier.send.assert_not_called()


def test_incident_not_found(service):

    with pytest.raises(IncidentNotFoundError):
        service.get_incident(999)


def test_duplicate_incident(service):

    incident = Incident(
        1, "Database outage", "P1"
    )

    service.create_incident(incident)

    with pytest.raises(DuplicateIncidentError):
        service.create_incident(incident)
