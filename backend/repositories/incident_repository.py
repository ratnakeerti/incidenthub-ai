
from abc import ABC, abstractmethod

from backend.models.incident import Incident
from backend.core.exceptions import DuplicateIncidentError
from backend.models.incident_query import IncidentQuery

class IncidentRepository(ABC):

    # Repositories are scoped to an organization.
    organization_id: int

    @abstractmethod
    def add(self, incident: Incident) -> None:
        pass

    @abstractmethod
    def save(self, incident: Incident) -> None:
        pass

    @abstractmethod
    def get_by_id(
        self, incident_id: int
    ) -> Incident | None:
        pass

    @abstractmethod
    def get_all(self) -> list[Incident]:
        pass

    @abstractmethod
    def delete(self, incident_id: int) -> bool:
        pass

    @abstractmethod
    def find(
        self, query: IncidentQuery
    ) -> tuple[list[Incident], int]:

        pass

class InMemoryIncidentRepository(IncidentRepository):

    def __init__(self, organization_id: int = 1):
        if organization_id <= 0:
            raise ValueError("Invalid organization ID")

        self.organization_id = organization_id
        self._incidents: dict[int, Incident] = {}

    def add(self, incident: Incident) -> None:

        if incident.incident_id in self._incidents:
            raise DuplicateIncidentError(
                incident.incident_id
            )

        self._incidents[incident.incident_id] = incident

    def save(self, incident: Incident) -> None:
        self._incidents[incident.incident_id] = incident

    def get_by_id(
        self, incident_id: int
    ) -> Incident | None:

        return self._incidents.get(incident_id)

    def get_all(self) -> list[Incident]:
        return list(self._incidents.values())

    def delete(self, incident_id: int) -> bool:
        return self._incidents.pop(
            incident_id, None
        ) is not None


    def find(
        self, query: IncidentQuery
    ) -> tuple[list[Incident], int]:

        incidents = self.get_all()

        if query.severity is not None:

            incidents = [
                incident
                for incident in incidents
                if incident.severity == query.severity
            ]

        if query.status is not None:

            incidents = [
                incident
                for incident in incidents
                if incident.status == query.status
            ]

        reverse = query.sort_order == "desc"

        if query.sort_by == "severity":

            incidents.sort(
                key=lambda incident: (
                    incident.severity,
                    incident.incident_id
                ),
                reverse=reverse
            )

        else:

            incidents.sort(
                key=lambda incident: incident.incident_id,
                reverse=reverse
            )

        total = len(incidents)

        start = query.offset

        end = start + query.page_size

        return incidents[start:end], total