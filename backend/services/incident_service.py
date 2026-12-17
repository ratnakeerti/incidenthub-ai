
import asyncio

from backend.db.unit_of_work import UnitOfWork
from backend.models.incident import Incident
from backend.services.notification import Notifier
from backend.services.ai_provider import AIProvider
from backend.repositories.incident_repository import (
    IncidentRepository
)
from backend.core.exceptions import (
    IncidentNotFoundError,
    DuplicateIncidentError
)
from backend.models.incident_query import IncidentQuery

class IncidentService:

    def __init__(
        self,
        repository: IncidentRepository,
        notifier: Notifier,
        ai_provider: AIProvider,
        unit_of_work: UnitOfWork
    ):
        self.repository = repository
        self.notifier = notifier
        self.ai_provider = ai_provider
        self.unit_of_work = unit_of_work

    def create_incident(self, incident: Incident) -> dict:

        try:
            self.repository.add(incident)
            self.unit_of_work.commit()

        except Exception:
            self.unit_of_work.rollback()
            raise

        return self.process_incident(incident)

    def process_incident(self, incident: Incident) -> dict:

        if incident.is_critical(incident.severity):
            self.notifier.send(
                f"Critical incident: {incident.title}"
            )

        return self.ai_provider.analyze(
            incident.get_details()
        )

    def get_incident(self, incident_id: int) -> Incident:
        incident = self.repository.get_by_id(incident_id)
        if incident is None:
            raise IncidentNotFoundError(incident_id)
        return incident

    def get_all_incidents(self) -> list[Incident]:
        return self.repository.get_all()

    def update_incident(
        self, incident_id: int, updates: dict
    ) -> Incident:

        try:
            incident = self.get_incident(incident_id)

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
            self.unit_of_work.commit()

            return incident

        except Exception:
            self.unit_of_work.rollback()
            raise


    def delete_incident(self, incident_id: int) -> None:

        try:
            if not self.repository.delete(incident_id):
                raise IncidentNotFoundError(incident_id)

            self.unit_of_work.commit()

        except Exception:
            self.unit_of_work.rollback()
            raise


    async def analyze_incident(
        self, incident_id: int
    ) -> dict:

        incident = self.get_incident(incident_id)

        return await self.ai_provider.analyze_async(
            incident.get_details()
        )


    async def analyze_all_incidents(self) -> list[dict]:

        incidents = self.repository.get_all()

        tasks = [
            self.ai_provider.analyze_async(
                incident.get_details()
            )
            for incident in incidents
        ]

        return await asyncio.gather(*tasks)



    def find_incidents(
        self, query: IncidentQuery
    ) -> dict:

        try:

            incidents, total = self.repository.find(query)

            total_pages = (
                total + query.page_size - 1
            ) // query.page_size

            return {
                "items": [
                    incident.get_details()
                    for incident in incidents
                ],

                "total": total,

                "page": query.page,

                "page_size": query.page_size,

                "total_pages": total_pages,

                "has_next": query.page < total_pages,

                "has_previous": query.page > 1
            }

        finally:

            self.unit_of_work.rollback()