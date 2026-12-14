from unittest.mock import Mock

from backend.models.incident import Incident
from backend.services.notification import Notifier
from backend.services.ai_provider import AIProvider
from backend.services.incident_service import IncidentService
from backend.repositories.incident_repository import (
    InMemoryIncidentRepository
)

import pytest

from backend.core.exceptions import (
    IncidentNotFoundError,
    DuplicateIncidentError
)

def test_critical_incident_notification():

    repository = InMemoryIncidentRepository()
    notifier = Mock(spec=Notifier)
    ai_provider = Mock(spec=AIProvider)

    ai_provider.analyze.return_value = {
        "summary": "Database outage"
    }

    service = IncidentService(
        repository, notifier, ai_provider
    )

    incident = Incident(1, "Database outage", "P1")

    service.create_incident(incident)

    assert repository.get_by_id(1) == incident

    notifier.send.assert_called_once_with(
        "Critical incident: Database outage"
    )

    ai_provider.analyze.assert_called_once_with(
        incident.get_details()
    )


def test_incident_not_found():

    service = IncidentService(
        InMemoryIncidentRepository(),
        Mock(spec=Notifier),
        Mock(spec=AIProvider)
    )

    with pytest.raises(IncidentNotFoundError):
        service.get_incident(100)

def test_duplicate_incident():

    service = IncidentService(
        InMemoryIncidentRepository(),
        Mock(spec=Notifier),
        Mock(spec=AIProvider)
    )

    incident = Incident(1, "Database outage", "P1")

    service.create_incident(incident)

    with pytest.raises(DuplicateIncidentError):
        service.create_incident(incident)