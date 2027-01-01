from uuid import UUID

from fastapi import (
    APIRouter,
    HTTPException,
    Response,
    status,
)
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from backend.db.session import SessionLocal
from backend.schemas.job import (
    JobAcceptedResponse,
    JobStatus,
    PersistentJobResponse,
)
from backend.services.redis_job_queue import (
    create_redis_client,
)
from backend.services.persistent_job_service import (
    JobPublicationError,
    PersistentJobService,
)
from typing import Annotated
from fastapi import Body, Header, HTTPException, Response

from backend.services.idempotency import (
    IdempotencyConflictError,
)
from backend.schemas.ai_analysis import (
    IncidentAnalysisRequest,
)
from backend.services.job_backpressure import (
    JobCapacityExceededError,
)

from backend.observability.metrics import (
    JOBS_REJECTED,
)

router = APIRouter(
    prefix="/demo/persistent-jobs",
    tags=["Persistent Background Jobs - Demo"],
)

redis_client = create_redis_client()

job_service = PersistentJobService(
    session_factory=SessionLocal,
    redis_client=redis_client,
)


@router.post(
    "",
    response_model=JobAcceptedResponse,
    status_code=202,
)
def submit_job(
    response: Response,
    incident: Annotated[
        IncidentAnalysisRequest | None,
        Body(),
    ] = None,
    idempotency_key: Annotated[
        str | None,
        Header(alias="Idempotency-Key"),
    ] = None,
):

    try:

        job = job_service.submit_job(
            idempotency_key=idempotency_key,
            incident=incident,
        )

    except IdempotencyConflictError:

        raise HTTPException(
            status_code=409,
            detail=(
                "Idempotency key already used "
                "with a different request"
            ),
        ) from None

    except ValueError:

        raise HTTPException(
            status_code=400,
            detail="Invalid job submission",
        ) from None

    except JobCapacityExceededError:
        JOBS_REJECTED.labels(
            reason="capacity"
        ).inc()
        raise HTTPException(
            status_code=503,
            detail=(
                "Background job capacity exceeded. "
                "Please retry later."
            ),
            headers={
                "Retry-After": "30",
            },
        ) from None

    except SQLAlchemyError:

        raise HTTPException(
            status_code=503,
            detail="Job persistence unavailable",
        ) from None

    status_url = (
        f"/api/v1/demo/persistent-jobs/{job.job_id}"
    )

    response.headers["Location"] = status_url

    if job.status in (
        JobStatus.COMPLETED,
        JobStatus.FAILED,
    ):

        response.status_code = 200

    return JobAcceptedResponse(
        job_id=job.job_id,
        status=job.status,
        status_url=status_url,
    )

@router.get("/queue-depth")
def get_queue_depth():

    try:
        return job_service.queue_metrics()

    except RedisError as exc:
        raise HTTPException(
            status_code=503,
            detail="Job queue unavailable",
        ) from exc


@router.get(
    "/{job_id}",
    response_model=PersistentJobResponse,
)
def get_job(job_id: UUID):

    try:

        job = job_service.get_job(job_id)

    except SQLAlchemyError as exc:

        raise HTTPException(
            status_code=503,
            detail="Job database unavailable",
        ) from exc

    if job is None:

        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    return job
