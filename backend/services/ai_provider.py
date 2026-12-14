
from abc import ABC, abstractmethod


class AIProvider(ABC):

    @abstractmethod
    def analyze(self, incident: dict) -> dict:
        pass


class MockAIProvider(AIProvider):

    def analyze(self, incident: dict) -> dict:
        return {
            "incident_id": incident["id"],
            "summary": incident["title"],
            "priority": incident["severity"],
            "recommendation": "Investigate application logs"
        }
