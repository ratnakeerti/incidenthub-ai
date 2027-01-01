
from uuid import UUID

from fastapi import (
    APIRouter,
    HTTPException,
    Response,
    status,
)
from redis.exceptions import RedisError

from backend.schemas.job import (
    JobAcceptedResponse,
    JobResponse,
)
from backend.services.redis_job_queue import (
    create_redis_client,
)
from backend.services.redis_job_service import (
    RedisJobService,
)


router = APIRouter(
    prefix="/demo/redis-jobs",
    tags=["Redis Background Jobs - Demo"],
)

redis_client = create_redis_client()

job_service = RedisJobService(redis_client)


@router.post(
    "",
    response_model=JobAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def submit_job(response: Response):

    try:
        job = job_service.create_job()

    except RedisError as exc:
        raise HTTPException(
            status_code=503,
            detail="Job submission service unavailable",
        ) from exc

    status_url = (
        f"/api/v1/demo/redis-jobs/{job.job_id}"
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
            "pending_jobs": job_service.queue_size()
        }

    except RedisError as exc:
        raise HTTPException(
            status_code=503,
            detail="Job queue unavailable",
        ) from exc


@router.get(
    "/{job_id}",
    response_model=JobResponse,
)
def get_job(job_id: UUID):

    try:
        job = job_service.get_job(job_id)

    except RedisError as exc:
        raise HTTPException(
            status_code=503,
            detail="Job status service unavailable",
        ) from exc

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    return job
