
from fastapi import FastAPI, HTTPException

from backend.services.incident_service import IncidentService
from backend.services.notification import SlackNotifier
from backend.services.ai_provider import MockAIProvider
from backend.repositories.incident_repository import (
    InMemoryIncidentRepository
)
from backend.models.incident import Incident

from backend.schemas.incident import (
    IncidentCreate,
    IncidentResponse
)

from fastapi import Response
from backend.schemas.incident import IncidentUpdate
from backend.core.exception_handlers import (
    register_exception_handlers
)
from typing import Annotated
from fastapi import Depends

from backend.core.dependencies import (
    get_incident_service
)

app = FastAPI(
    title="IncidentHub AI",
    description="AI-powered incident management platform",
    version="1.0.0"
)

register_exception_handlers(app)

# service = IncidentService(
#     repository=InMemoryIncidentRepository(),
#     notifier=SlackNotifier(),
#     ai_provider=MockAIProvider()
# )
IncidentServiceDep = Annotated[
    IncidentService,
    Depends(get_incident_service)
]

@app.get("/")
def root():
    return {"message": "Welcome to IncidentHub AI"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get(
    "/incidents",
    response_model=list[IncidentResponse]
)

def get_incidents(service: IncidentServiceDep):

    return [
        incident.get_details()
        for incident in service.get_all_incidents()
    ]

@app.get(
    "/incidents/{incident_id}",
    response_model=IncidentResponse
)
def get_incident(
    incident_id: int,
    service: IncidentServiceDep
):
    return service.get_incident(
        incident_id
    ).get_details()

@app.post(
    "/incidents",
    response_model=IncidentResponse,
    status_code=201
)
def create_incident(
    data: IncidentCreate,
    service: IncidentServiceDep
):
    incident = Incident(
        incident_id=data.incident_id,
        title=data.title,
        severity=data.severity
    )

    service.create_incident(incident)

    return incident.get_details()

@app.patch(
    "/incidents/{incident_id}",
    response_model=IncidentResponse
)
def update_incident(
    incident_id: int,
    data: IncidentUpdate,
    service: IncidentServiceDep
):
    incident = service.update_incident(
        incident_id,
        data.model_dump(exclude_unset=True)
    )

    return incident.get_details()

@app.delete(
    "/incidents/{incident_id}",
    status_code=204
)
def delete_incident(
    incident_id: int,
    service: IncidentServiceDep
):
    service.delete_incident(incident_id)

    return Response(status_code=204)


@app.post("/incidents/{incident_id}/analyze")
async def analyze_incident(
    incident_id: int,
    service: IncidentServiceDep
):
    return await service.analyze_incident(
        incident_id
    )


@app.post("/analysis/incidents")
async def analyze_all_incidents(
    service: IncidentServiceDep
):
    return await service.analyze_all_incidents()
