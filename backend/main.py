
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

app = FastAPI(
    title="IncidentHub AI",
    description="AI-powered incident management platform",
    version="1.0.0"
)

register_exception_handlers(app)

service = IncidentService(
    repository=InMemoryIncidentRepository(),
    notifier=SlackNotifier(),
    ai_provider=MockAIProvider()
)


@app.get("/")
def root():
    return {"message": "Welcome to IncidentHub AI"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/incidents")
def get_incidents():
    return [
        incident.get_details()
        for incident in service.get_all_incidents()
    ]

@app.get(
    "/incidents/{incident_id}",
    response_model=IncidentResponse
)
def get_incident(incident_id: int):

    return service.get_incident(
        incident_id
    ).get_details()

@app.get("/info")
def application_info():
    return {
        "name": "IncidentHub AI",
        "version": "1.0.0"
    }


@app.post(
    "/incidents",
    response_model=IncidentResponse,
    status_code=201
)
def create_incident(data: IncidentCreate):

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
    data: IncidentUpdate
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
def delete_incident(incident_id: int):

    service.delete_incident(incident_id)

    return Response(status_code=204)