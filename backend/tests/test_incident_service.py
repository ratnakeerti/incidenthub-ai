from unittest.mock import Mock

from backend.models.incident import Incident
from backend.services.notification import Notifier
from backend.services.ai_provider import AIProvider
from backend.services.incident_service import IncidentService
from backend.repositories.incident_repository import (
    InMemoryIncidentRepository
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