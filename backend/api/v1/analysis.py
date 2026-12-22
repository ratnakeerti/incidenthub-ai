
import asyncio

from fastapi import APIRouter

from backend.core.dependencies import IncidentServiceDep
from fastapi import Depends
from backend.core.auth import get_current_user
from backend.core.authorization import require_permission
from backend.models.permission import Permission

router = APIRouter(
    tags=["AI Analysis"],
    dependencies=[
        Depends(get_current_user),
        Depends(require_permission(
            Permission.INCIDENT_ANALYZE
        ))
    ]
)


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
