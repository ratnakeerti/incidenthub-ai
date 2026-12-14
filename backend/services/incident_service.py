
from backend.models.incident import Incident
from backend.services.notification import Notifier
from backend.services.ai_provider import AIProvider
from backend.repositories.incident_repository import (
    IncidentRepository
)


class IncidentService:

    def __init__(
        self,
        repository: IncidentRepository,
        notifier: Notifier,
        ai_provider: AIProvider
    ):
        self.repository = repository
        self.notifier = notifier
        self.ai_provider = ai_provider

    def create_incident(self, incident: Incident) -> dict:
        self.repository.save(incident)
        return self.process_incident(incident)

    def process_incident(self, incident: Incident) -> dict:

        if incident.is_critical(incident.severity):
            self.notifier.send(
                f"Critical incident: {incident.title}"
            )

        return self.ai_provider.analyze(
            incident.get_details()
        )

    def get_incident(self, incident_id: int) -> Incident | None:
        return self.repository.get_by_id(incident_id)

    def get_all_incidents(self) -> list[Incident]:
        return self.repository.get_all()

    def update_incident(
        self,
        incident_id: int,
        updates: dict
    ) -> Incident | None:

        incident = self.repository.get_by_id(incident_id)

        if incident is None:
            return None

        if updates.get("title") is not None:
            incident.title = updates["title"]

        if updates.get("severity") is not None:
            incident.severity = updates["severity"]

        status = updates.get("status")

        if status is not None and status != incident.status:

            if status == "RESOLVED":
                incident.resolve()

            elif status == "OPEN":
                incident.reopen()

        self.repository.save(incident)

        return incident


    def delete_incident(self, incident_id: int) -> bool:
        return self.repository.delete(incident_id)

