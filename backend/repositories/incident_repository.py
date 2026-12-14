
from abc import ABC, abstractmethod
from backend.models.incident import Incident


class IncidentRepository(ABC):

    @abstractmethod
    def save(self, incident: Incident) -> None:
        pass

    @abstractmethod
    def get_by_id(self, incident_id: int) -> Incident | None:
        pass

    @abstractmethod
    def get_all(self) -> list[Incident]:
        pass

    @abstractmethod
    def delete(self, incident_id: int) -> bool:
        pass

class InMemoryIncidentRepository(IncidentRepository):

    def __init__(self):
        self._incidents = {}

    def save(self, incident: Incident) -> None:
        self._incidents[incident.incident_id] = incident

    def get_by_id(self, incident_id: int) -> Incident | None:
        return self._incidents.get(incident_id)

    def get_all(self) -> list[Incident]:
        return list(self._incidents.values())

    def delete(self, incident_id: int) -> bool:
        return self._incidents.pop(
            incident_id, None
        ) is not None

