from prometheus_client import (
    Counter,
    Gauge,
    Histogram,
)


JOBS_SUBMITTED = Counter(
    "incidenthub_jobs_submitted_total",
    "New background jobs submitted",
    ["job_type"],
)


JOB_EXECUTIONS = Counter(
    "incidenthub_job_executions_total",
    "Background job execution outcomes",
    ["job_type", "outcome"],
)


JOB_EXECUTION_DURATION = Histogram(
    "incidenthub_job_execution_duration_seconds",
    "Background job execution duration",
    ["job_type"],
    buckets=(
        0.01,
        0.05,
        0.1,
        0.5,
        1,
        2,
        5,
        10,
        30,
        60,
        120,
        300,
    ),
)


ACTIVE_JOBS = Gauge(
    "incidenthub_active_jobs",
    "Jobs currently executing in this process",
)


AI_TOKENS = Counter(
    "incidenthub_ai_tokens_total",
    "Tokens reported by successful AI invocations",
    ["provider", "direction"],
)


JOBS_REJECTED = Counter(
    "incidenthub_jobs_rejected_total",
    "Job submissions rejected by admission control",
    ["reason"],
)