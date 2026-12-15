
import asyncio

from abc import ABC, abstractmethod


class AIProvider(ABC):

    @abstractmethod
    def analyze(self, incident: dict) -> dict:
        pass

    async def analyze_async(
        self, incident: dict
    ) -> dict:

        return await asyncio.to_thread(
            self.analyze, incident
        )


class MockAIProvider(AIProvider):

    def analyze(self, incident: dict) -> dict:

        return {
            "incident_id": incident["id"],
            "summary": incident["title"],
            "priority": incident["severity"],
            "recommendation":
                "Investigate application logs"
        }

    async def analyze_async(
        self, incident: dict
    ) -> dict:

        # Simulate external AI API latency
        await asyncio.sleep(2)

        return self.analyze(incident)
