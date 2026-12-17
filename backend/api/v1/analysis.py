
import asyncio

from fastapi import APIRouter

from backend.core.dependencies import IncidentServiceDep


router = APIRouter(tags=["AI Analysis"])


@router.post("/incidents/{incident_id}/analyze")
def analyze_incident(
    incident_id: int,
    service: IncidentServiceDep
):

    incident = service.get_incident(incident_id)
    incident_data = incident.get_details()

    service.unit_of_work.rollback()

    return asyncio.run(
        service.ai_provider.analyze_async(
            incident_data
        )
    )


@router.post("/analysis/incidents")
def analyze_all_incidents(
    service: IncidentServiceDep
):

    incidents = service.get_all_incidents()

    incident_data = [
        incident.get_details()
        for incident in incidents
    ]

    service.unit_of_work.rollback()

    async def analyze():

        return await asyncio.gather(*[
            service.ai_provider.analyze_async(data)
            for data in incident_data
        ])

    return asyncio.run(analyze())
