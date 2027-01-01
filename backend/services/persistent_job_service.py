import logging
import time
import os
import socket

from uuid import uuid4
from sqlalchemy.exc import IntegrityError
from backend.schemas.job import ClaimedJob
from backend.repositories.job_outbox_repository import (
    JobOutboxRepository,
)
from backend.services.idempotency import (
    IdempotencyConflictError,
    generate_request_fingerprint,
    hash_idempotency_key,
    normalize_idempotency_key,
)

from uuid import UUID, uuid4

from redis import Redis
from redis.exceptions import RedisError

from backend.repositories.background_job_repository import (
    BackgroundJobRepository,
)
from backend.schemas.job import (
    JobMessage,
    JobType,
    PersistentJobResponse,
)
from datetime import (
    datetime,
    timedelta,
    timezone,
)

from backend.services.retry_policy import (
    PermanentJobError,
    RetryPolicy,
    RetryableJobError,
)

from backend.services.retry_job_queue import (
    RetryJobQueue,
)

from sqlalchemy import func, select

from backend.db.models.job_outbox import JobOutbox
from backend.schemas.ai_analysis import (
    IncidentAnalysisRequest,
    demo_incident,
)
from backend.services.ai.base import AIProvider
from backend.services.ai.mock_provider import (
    MockAIProvider,
)
from time import perf_counter

from backend.services.job_heartbeat import (
    JobHeartbeat,
)

from backend.observability.metrics import (
    ACTIVE_JOBS,
    AI_TOKENS,
    JOB_EXECUTIONS,
    JOB_EXECUTION_DURATION,
    JOBS_SUBMITTED,
)
import os
from backend.services.job_backpressure import (
    JobAdmissionPolicy,
)

logger = logging.getLogger(__name__)

PERSISTENT_QUEUE_KEY = (
    "incidenthub:jobs:persistent:pending"
)


class JobPublicationError(RuntimeError):

    def __init__(self, job_id: UUID):
        self.job_id = job_id

        super().__init__(
            f"Job publication outcome uncertain: {job_id}"
        )


class PersistentJobService:

    def __init__(
        self,
        session_factory,
        redis_client: Redis,
        retry_policy: RetryPolicy | None = None,
        ai_provider: AIProvider | None = None,
    ):
        self._session_factory = session_factory
        self._redis = redis_client

        self._retry_policy = (
            retry_policy or RetryPolicy()
        )

        self._retry_queue = RetryJobQueue(
            redis_client
        )

        self._worker_id = (
            f"{socket.gethostname()}:"
            f"{os.getpid()}:"
            f"{uuid4().hex[:8]}"
        )[:128]

        self._lease_seconds = 60
        self._ai_provider = (
            ai_provider
            if ai_provider is not None
            else MockAIProvider()
        )
        self._admission_policy = JobAdmissionPolicy(
        max_outstanding_jobs=int(
            os.getenv(
                "MAX_OUTSTANDING_JOBS",
                "1000",
            )
        )
    )

    
    def submit_job(
        self,
        idempotency_key: str | None = None,
        incident: IncidentAnalysisRequest | None = None,
    ):

        incident = (
            incident
            if incident is not None
            else demo_incident()
        )

        normalized_key = normalize_idempotency_key(
            idempotency_key
        )

        key_hash = hash_idempotency_key(
            normalized_key
        )

        job_type = JobType.INCIDENT_ANALYSIS

        fingerprint = generate_request_fingerprint(
            {
                "job_type": job_type.value,
                "incident": incident.model_dump(
                    mode="json"
                ),
            }
        )

        if key_hash is not None:

            existing = self._get_idempotent_job(
                key_hash,
                fingerprint,
            )

            if existing is not None:

                return existing

        job_id = uuid4()

        try:

            with self._session_factory() as session:

                with session.begin():

                    repository = BackgroundJobRepository(
                        session
                    )

                    self._admission_policy.validate(
                        repository.count_outstanding_jobs()
                    )

                    # Retain the existing repository.create()
                    # and transactional outbox implementation.
                    job = repository.create(
                        job_id=job_id,
                        job_type=job_type,
                        max_attempts=(
                            self._retry_policy.max_attempts
                        ),
                        idempotency_key_hash=key_hash,
                        request_fingerprint=fingerprint,
                        input_payload=(
                            incident.model_dump_json()
                        ),
                    )

                    message = JobMessage(
                        job_id=job.job_id,
                        job_type=job.job_type,
                        created_at=job.created_at,
                    )

                    JobOutboxRepository(
                        session
                    ).create(message)

                    JOBS_SUBMITTED.labels(
                        job_type=job.job_type.value
                    ).inc()

            return job

        except IntegrityError:

            if key_hash is not None:

                existing = self._get_idempotent_job(
                    key_hash,
                    fingerprint,
                )

                if existing is not None:

                    return existing

            raise


    def get_job(
        self,
        job_id: UUID,
    ) -> PersistentJobResponse | None:

        with self._session_factory() as session:

            repository = BackgroundJobRepository(
                session
            )

            return repository.get(job_id)

    
    def _execute(
        self,
        job: ClaimedJob,
    ) -> str:

        if job.job_type != JobType.INCIDENT_ANALYSIS:

            raise PermanentJobError(
                "Unsupported job type"
            )

        incident = job.incident_input

        if incident is None:

            raise PermanentJobError(
                "Incident analysis input is missing"
            )

        result = self._ai_provider.analyze_incident(
            incident
        )

        if result.input_tokens is not None:

            AI_TOKENS.labels(
                provider=result.provider,
                direction="input",
            ).inc(result.input_tokens)

        if result.output_tokens is not None:

            AI_TOKENS.labels(
                provider=result.provider,
                direction="output",
            ).inc(result.output_tokens)

        return result.model_dump_json()

    
    def process_job(
        self,
        message: JobMessage,
    ) -> bool:

        with self._session_factory() as session:

            with session.begin():

                repository = (
                    BackgroundJobRepository(session)
                )

                job = repository.claim(
                    job_id=message.job_id,
                    worker_id=self._worker_id,
                    lease_seconds=self._lease_seconds,
                )

        if job is None:

            return False

        job_type = job.job_type.value

        started_at = perf_counter()

        ACTIVE_JOBS.inc()

        outcome = "infrastructure_error"

        logger.info(
            "job_execution_started",
            extra={
                "job_id": str(job.job_id),
                "worker_id": self._worker_id,
                "attempt_count": job.attempt_count,
            },
        )

        try:

            with JobHeartbeat(
                session_factory=self._session_factory,
                job_id=job.job_id,
                execution_token=job.execution_token,
                interval_seconds=15,
                lease_seconds=self._lease_seconds,
            ) as heartbeat:

                try:

                    result = self._execute(job)

                except Exception as exc:

                    if heartbeat.ownership_lost:

                        outcome = "ownership_lost"

                        return False

                    self._handle_execution_failure(
                        job,
                        exc,
                    )

                    outcome = "execution_error"

                    return False

                if heartbeat.ownership_lost:

                    outcome = "ownership_lost"

                    return False

                with self._session_factory() as session:

                    with session.begin():

                        repository = (
                            BackgroundJobRepository(
                                session
                            )
                        )

                        completed = repository.complete(
                            job_id=job.job_id,
                            result=result,
                            execution_token=(
                                job.execution_token
                            ),
                        )

                outcome = (
                    "completed"
                    if completed
                    else "ownership_lost"
                )

                return completed

        finally:

            duration = (
                perf_counter() - started_at
            )

            ACTIVE_JOBS.dec()

            JOB_EXECUTIONS.labels(
                job_type=job_type,
                outcome=outcome,
            ).inc()

            JOB_EXECUTION_DURATION.labels(
                job_type=job_type,
            ).observe(duration)

            logger.info(
                f"job_execution_{outcome}",
                extra={
                    "job_id": str(job.job_id),
                    "worker_id": self._worker_id,
                    "attempt_count": job.attempt_count,
                    "duration_seconds": round(
                        duration,
                        3,
                    ),
                },
            )


    def queue_size(self) -> int:

        return self._redis.llen(
            PERSISTENT_QUEUE_KEY
        )


    def _handle_execution_failure(
        self,
        job: ClaimedJob,
        error: Exception,
    ) -> None:

        retryable = self._retry_policy.should_retry(
            error=error,
            attempt_count=job.attempt_count,
            max_attempts=job.max_attempts,
        )

        if retryable:

            delay = (
                self._retry_policy.calculate_delay(
                    job.attempt_count
                )
            )

            retry_at = (
                datetime.now(timezone.utc)
                + timedelta(seconds=delay)
            )

            # Match the MySQL DATETIME precision.
            # Round up to avoid scheduling early.
            if retry_at.microsecond:
                retry_at = (
                    retry_at + timedelta(seconds=1)
                ).replace(microsecond=0)

            with self._session_factory() as session:
                with session.begin():

                    repository = BackgroundJobRepository(
                        session
                    )

                    updated = repository.schedule_retry(
                        job_id=job.job_id,
                        error="Temporary processing failure",
                        next_retry_at=retry_at.replace(
                            tzinfo=None
                        ),
                        execution_token=job.execution_token,
                    )

            if not updated:
                return

            message = JobMessage(
                job_id=job.job_id,
                job_type=job.job_type,
                created_at=job.created_at,
            )

            try:

                self._retry_queue.schedule(
                    message,
                    retry_at,
                )

            except RedisError:

                logger.exception(
                    "Retry saved in MySQL but "
                    "Redis scheduling failed: %s",
                    job.job_id,
                )

            logger.info(
                "Retry scheduled: job=%s attempt=%s "
                "retry_at=%s",
                job.job_id,
                job.attempt_count,
                retry_at,
            )

            return

        # Permanent failure or attempts exhausted.
        error_message = (
            "Temporary processing failure; "
            "maximum attempts exhausted"
            if isinstance(error, RetryableJobError)
            else "Background processing failed"
        )

        with self._session_factory() as session:
            with session.begin():

                repository = BackgroundJobRepository(
                    session
                )

                updated = repository.fail(
                    job_id=job.job_id,
                    error=error_message,
                    execution_token=job.execution_token,
                )

                failed_job = (
                    repository.get(job.job_id)
                    if updated
                    else None
                )

        if failed_job is None:
            return

        try:

            self._retry_queue.publish_dead_letter(
                failed_job
            )

        except RedisError:

            logger.exception(
                "Failed job persisted but DLQ "
                "publication failed: %s",
                job.job_id,
            )

        logger.error(
            "Job permanently failed: %s",
            job.job_id,
        )

    def queue_metrics(self) -> dict[str, int]:

        with self._session_factory() as session:

            unpublished = session.scalar(
                select(func.count())
                .select_from(JobOutbox)
                .where(
                    JobOutbox.published_at.is_(None)
                )
            )

        return {
            "pending_messages": self.queue_size(),
            "delayed_messages": (
                self._retry_queue.delayed_count()
            ),
            "dead_letter_messages": (
                self._retry_queue.dead_letter_count()
            ),
            "unpublished_events": unpublished or 0,
        }

    def _get_idempotent_job(
        self,
        key_hash: str,
        fingerprint: str,
    ) -> PersistentJobResponse | None:

        with self._session_factory() as session:

            repository = BackgroundJobRepository(
                session
            )

            existing = (
                repository.find_by_idempotency_key(
                    key_hash
                )
            )

            if existing is None:
                return None

            if (
                existing.request_fingerprint
                != fingerprint
            ):
                raise IdempotencyConflictError(
                    "Idempotency key already used "
                    "for a different request"
                )

            return repository.get(
                UUID(existing.job_id)
            )