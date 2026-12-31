
from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel
from backend.schemas.ai_analysis import (
    IncidentAnalysisRequest,
)

class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    RETRY_SCHEDULED = "retry_scheduled"
    COMPLETED = "completed"
    FAILED = "failed"


class JobAcceptedResponse(BaseModel):
    job_id: UUID
    status: JobStatus
    status_url: str


class JobResponse(BaseModel):
    job_id: UUID
    status: JobStatus
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    result: str | None = None
    error: str | None = None


class JobType(str, Enum):
    INCIDENT_ANALYSIS = "incident_analysis"


class JobMessage(BaseModel):
    job_id: UUID
    job_type: JobType
    created_at: datetime

class PersistentJobResponse(JobResponse):
    job_type: JobType
    updated_at: datetime

    attempt_count: int = 0
    max_attempts: int = 4

    next_retry_at: datetime | None = None

class ClaimedJob(PersistentJobResponse):

    worker_id: str

    execution_token: str

    lease_expires_at: datetime

    incident_input: IncidentAnalysisRequest | None = None