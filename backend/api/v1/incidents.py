
from fastapi import APIRouter, Response

from backend.core.dependencies import IncidentServiceDep
from backend.models.incident import Incident
from backend.schemas.incident import (
    IncidentCreate,
    IncidentResponse,
    IncidentUpdate
)
from typing import Annotated

from fastapi import Query

from backend.models.incident_query import IncidentQuery

from backend.schemas.pagination import (
    IncidentQueryParams,
    PaginatedIncidentResponse
)

router = APIRouter(
    prefix="/incidents",
    tags=["Incidents"]
)


@router.get("", response_model=list[IncidentResponse])
def get_incidents(service: IncidentServiceDep):

    return [
        incident.get_details()
        for incident in service.get_all_incidents()
    ]


@router.get(
    "/search",
    response_model=PaginatedIncidentResponse
)
def search_incidents(
    params: Annotated[IncidentQueryParams, Query()],
    service: IncidentServiceDep
):

    query = IncidentQuery(
        **params.model_dump()
    )

    return service.find_incidents(query)

@router.get(
    "/{incident_id}",
    response_model=IncidentResponse
)
def get_incident(
    incident_id: int,
    service: IncidentServiceDep
):
    return service.get_incident(
        incident_id
    ).get_details()


@router.post(
    "",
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


@router.patch(
    "/{incident_id}",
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


@router.delete("/{incident_id}", status_code=204)
def delete_incident(
    incident_id: int,
    service: IncidentServiceDep
):
    service.delete_incident(incident_id)

    return Response(status_code=204)
