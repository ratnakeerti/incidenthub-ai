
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
    PersistentJobResponse,
)
from backend.services.redis_job_queue import (
    create_redis_client,
)
from backend.services.persistent_job_service import (
    JobPublicationError,
    PersistentJobService,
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
    status_code=status.HTTP_202_ACCEPTED,
)
def submit_job(response: Response):

    try:

        job = job_service.submit_job()

    except JobPublicationError as exc:

        status_url = (
            f"/api/v1/demo/persistent-jobs/{exc.job_id}"
        )

        raise HTTPException(
            status_code=503,
            detail={
                "message": (
                    "Job saved but publication "
                    "could not be confirmed"
                ),
                "job_id": str(exc.job_id),
                "status_url": status_url,
            },
            headers={
                "Location": status_url
            },
        ) from exc

    except SQLAlchemyError as exc:

        raise HTTPException(
            status_code=503,
            detail="Job persistence unavailable",
        ) from exc

    status_url = (
        f"/api/v1/demo/persistent-jobs/{job.job_id}"
    )

    response.headers["Location"] = status_url

    return JobAcceptedResponse(
        job_id=job.job_id,
        status=job.status,
        status_url=status_url,
    )


@router.get("/queue-depth")
def get_queue_depth():

    try:

        return {
            "pending_messages": (
                job_service.queue_size()
            )
        }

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
