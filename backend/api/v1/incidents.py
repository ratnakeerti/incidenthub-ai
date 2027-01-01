from typing import Annotated

from fastapi import (
    APIRouter,
    Response,
    Depends,
    Query
)

from backend.core.dependencies import IncidentServiceDep
from backend.core.auth import get_current_user, CurrentUserDep
from backend.core.exceptions import IncidentNotFoundError

from backend.core.authorization import require_permission

from backend.models.permission import Permission
from backend.models.incident import Incident
from backend.models.incident_query import IncidentQuery

from backend.schemas.incident import (
    IncidentCreate,
    IncidentResponse,
    IncidentUpdate
)

from backend.schemas.pagination import (
    IncidentQueryParams,
    PaginatedIncidentResponse
)
from uuid import UUID, uuid4
from fastapi import Request

router = APIRouter(
    prefix="/incidents",
    tags=["Incidents"],
    dependencies=[Depends(get_current_user)]
)

def get_request_correlation_id(
    request: Request,
) -> UUID:
    request_id = getattr(
        request.state,
        "request_id",
        None,
    )
    if request_id is not None:
        try:
            return UUID(str(request_id))
        except ValueError:
            pass
    return uuid4()

@router.get(
    "",
    response_model=list[IncidentResponse],
    dependencies=[
        Depends(require_permission(
            Permission.INCIDENT_READ
        ))
    ]
)
def get_incidents(service: IncidentServiceDep):

    return [
        incident.get_details()
        for incident in service.get_all_incidents()
    ]

@router.get(
    "/search",
    response_model=PaginatedIncidentResponse,
    dependencies=[
        Depends(require_permission(
            Permission.INCIDENT_READ
        ))
    ]
)
def search_incidents(
    params: Annotated[IncidentQueryParams, Query()],
    service: IncidentServiceDep
):

    query = IncidentQuery(**params.model_dump())

    return service.find_incidents(query)

@router.get(
    "/{incident_id}",
    response_model=IncidentResponse,
    dependencies=[
        Depends(require_permission(
            Permission.INCIDENT_READ
        ))
    ]
)
def get_incident(
    incident_id: int,
    service: IncidentServiceDep,
    current_user: CurrentUserDep,
):
    incident = service.get_cached_incident(
        incident_id=incident_id,
        organization_id=current_user.organization_id,
    )

    if incident is None:
        raise IncidentNotFoundError(incident_id)

    return incident

@router.post(
    "",
    response_model=IncidentResponse,
    status_code=201,
    dependencies=[
        Depends(require_permission(
            Permission.INCIDENT_CREATE
        ))
    ]
)
def create_incident(
    data: IncidentCreate,
    service: IncidentServiceDep,
    request: Request,
):
    incident = Incident(
        incident_id=data.incident_id,
        title=data.title,
        severity=data.severity,
    )
    service.create_incident(
        incident,
        correlation_id=(
            get_request_correlation_id(request)
        ),
    )
    return incident.get_details()

@router.patch(
    "/{incident_id}",
    response_model=IncidentResponse,
    dependencies=[
        Depends(require_permission(
            Permission.INCIDENT_UPDATE
        ))
    ]
)
def update_incident(
    incident_id: int,
    data: IncidentUpdate,
    service: IncidentServiceDep,
    request: Request,
):
    incident = service.update_incident(
        incident_id,
        data.model_dump(exclude_unset=True),
        correlation_id=(
            get_request_correlation_id(request)
        ),
    )
    return incident.get_details()

@router.delete(
    "/{incident_id}",
    status_code=204,
    dependencies=[
        Depends(require_permission(
            Permission.INCIDENT_DELETE
        ))
    ]
)
def delete_incident(
    incident_id: int,
    service: IncidentServiceDep,
    request: Request,
):
    service.delete_incident(
        incident_id,
        correlation_id=(
            get_request_correlation_id(request)
        ),
    )
    return Response(status_code=204)