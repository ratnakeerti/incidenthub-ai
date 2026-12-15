
import pytest

from backend.models.incident import Incident
from backend.services.ai_provider import MockAIProvider


@pytest.mark.asyncio
async def test_async_incident_analysis():

    provider = MockAIProvider()

    incident = Incident(
        1, "Database outage", "P1"
    )

    result = await provider.analyze_async(
        incident.get_details()
    )

    assert result["incident_id"] == 1
    assert result["priority"] == "P1"
    assert result["summary"] == "Database outage"
