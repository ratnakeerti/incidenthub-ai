
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    HTTPException,
    Response,
    status,
)

from backend.schemas.job import (
    JobAcceptedResponse,
    JobResponse,
)
from backend.services.background_job_service import (
    background_job_service,
)


router = APIRouter(
    prefix="/demo/background-jobs",
    tags=["Background Jobs - Demo"],
)


@router.post(
    "",
    response_model=JobAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_background_job(
    background_tasks: BackgroundTasks,
    response: Response,
):
    job = background_job_service.create_job()

    background_tasks.add_task(
        background_job_service.process_job,
        job.job_id,
    )

    status_url = (
        f"/api/v1/demo/background-jobs/{job.job_id}"
    )

    response.headers["Location"] = status_url

    return JobAcceptedResponse(
        job_id=job.job_id,
        status=job.status,
        status_url=status_url,
    )


@router.get(
    "/{job_id}",
    response_model=JobResponse,
)
async def get_background_job(job_id: UUID):
    job = background_job_service.get_job(job_id)

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Background job not found",
        )

    return job
