
from fastapi import APIRouter

from backend.core.dependencies import IncidentServiceDep

router = APIRouter(tags=["AI Analysis"])


@router.post("/incidents/{incident_id}/analyze")
async def analyze_incident(
    incident_id: int,
    service: IncidentServiceDep
):
    return await service.analyze_incident(
        incident_id
    )


@router.post("/analysis/incidents")
async def analyze_all_incidents(
    service: IncidentServiceDep
):
    return await service.analyze_all_incidents()
