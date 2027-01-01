# IncidentHub AI

An AI-powered, multi-tenant incident management platform built using Python, FastAPI and MySQL, designed to demonstrate enterprise backend architecture, security, scalability and AI integration.

**Target release:** v0.5.0 — Background Jobs & Asynchronous Processing

Release documentation assumes the lesson changes have been applied locally. Validate the implementation before tagging the release. Live AWS Bedrock inference is deferred to extended learning.

## Project Overview

IncidentHub AI provides a secure foundation for managing, analyzing and tracking operational incidents across multiple organizations.

The project demonstrates clean architecture, SOLID principles, REST API design, database persistence, authentication, authorization, tenant isolation and automated testing.

## Core Features

### Incident Management
- Incident creation, retrieval, updates and deletion
- Severity and status management
- Pagination, filtering and sorting
- Optimistic locking and concurrency control
- Asynchronous incident analysis interface with a mock AI provider

### Authentication & Authorization
- Argon2id password hashing
- JWT-based authentication
- Access and refresh token management
- Refresh token rotation and reuse detection
- Session revocation and logout
- Role-Based Access Control (RBAC)
- ADMIN, ENGINEER and VIEWER roles

### Multi-Tenancy
- Organization-based data isolation
- Tenant-scoped repository architecture
- Resource-level authorization
- Organization status validation
- Cross-tenant access protection

### API Security
- Fixed-window rate limiting, with Redis-backed distributed counters and Lua-based atomic operations from the Redis module
- CORS configuration
- Security response headers
- Request correlation IDs
- Security event logging
- Centralized exception handling
- Request and response validation

### Database & Reliability
- MySQL persistence
- SQLAlchemy ORM
- Alembic database migrations
- Repository and Unit of Work patterns
- Transaction management
- Composite database indexes
- Unit, API and database integration testing

### Redis Integration
- Shared Redis infrastructure for caching and distributed rate limiting
- Expiration (TTL) and atomic counter operations
- Lua-based rate limiting; verify scripting support in the configured Redis server

### Background Jobs & Asynchronous Processing
- HTTP 202 submission and polling-based job status retrieval
- Independent Redis-backed workers and durable MySQL job state
- Atomic lifecycle transitions, bounded retries, exponential backoff and jitter
- Delayed retry scheduling and dead-letter queue (DLQ)
- Idempotency keys, request fingerprints and transactional outbox
- Execution ownership tokens, expiring leases, heartbeat renewal and recovery
- Soft admission control, graceful shutdown and horizontal worker scaling
- Structured worker logs and process-local Prometheus metrics

### AI Analysis
- Provider abstraction with dependency injection and factory selection
- Mock provider for local development; Bedrock adapter prepared for future validation
- Versioned prompts, validated incident input and structured Pydantic output
- Persisted analysis results, model metadata and reported token usage
- Mandatory human review; suggested causes are hypotheses, not confirmed findings

## Technology Stack

| Layer | Technology |
|---|---|
| Programming Language | Python |
| Backend Framework | FastAPI |
| Validation | Pydantic |
| Database | MySQL 8.4 |
| ORM | SQLAlchemy |
| Database Migrations | Alembic |
| Authentication | PyJWT |
| Password Security | Argon2id |
| Cache, rate limiting and job transport | Redis |
| AI integration | Mock provider; Boto3 Bedrock adapter (live integration deferred) |
| Observability | Python logging, Prometheus client |
| Containerization | Docker Compose |
| Testing | Pytest, HTTPX |
| API Documentation | Swagger UI, OpenAPI |
| Version Control | Git, GitHub |

## Architecture

```mermaid
flowchart TD
    Client[Client Applications]
    Middleware[Security Middleware]
    Auth[Authentication and RBAC]
    API[FastAPI Routers]
    Service[Service Layer]
    Repository[Tenant-Scoped Repository]
    UOW[Unit of Work]
    DB[(MySQL)]
    AI[Mock AI Provider]

    Client --> Middleware
    Middleware --> Auth
    Auth --> API
    API --> Service
    Service --> Repository
    Service --> UOW
    Service --> AI
    Repository --> DB
    UOW --> DB
```

### Asynchronous job architecture

```mermaid
flowchart TD
    Client[Client] --> API[Demo job API]
    API --> DB[(MySQL jobs and outbox)]
    DB --> Publisher[Outbox publisher]
    Publisher --> Ready[(Redis ready queue)]
    Ready --> Worker[Independent workers]
    Worker --> Provider[AI provider interface]
    Provider --> Mock[Mock provider]
    Provider -. future live integration .-> Bedrock[AWS Bedrock]
    Worker --> DB
    Worker --> Delayed[(Redis delayed queue)]
    Delayed --> Scheduler[Retry scheduler]
    Scheduler --> DB
    Worker --> DLQ[(Redis dead-letter queue)]
    Recovery[Recovery worker] --> DB
    Worker --> Metrics[Worker metrics and logs]
    API --> Metrics
```

The protected incident APIs and the learning-only job demo APIs are separate. The demo routes do not implement tenant-scoped authorization. Use synthetic data and local access only.

## Project Structure

```text
incidenthub-ai/
├── backend/
│   ├── api/
│   │   └── v1/
│   ├── core/
│   ├── db/
│   │   └── models/
│   ├── middleware/
│   ├── models/
│   ├── repositories/
│   ├── schemas/
│   ├── services/
│   │   └── ai/
│   ├── observability/
│   ├── workers/
│   └── main.py
├── alembic/
├── tests/
├── .env.example
├── .gitignore
├── alembic.ini
├── docker-compose.yml
├── pytest.ini
├── requirements.txt
└── README.md
```

## Local Development Setup

### Prerequisites

- Python 3.11+
- Docker Desktop
- Git

### Clone the repository

```bash
git clone https://github.com/ratnakeerti/incidenthub-ai.git
cd incidenthub-ai
```

### Create a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Install dependencies

```bash
python -m pip install -r requirements.txt
```

### Configure environment variables

```powershell
Copy-Item .env.example .env
```

Configure local database credentials and generate a secure JWT secret:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Set the generated value as `JWT_SECRET_KEY` in `.env`.

Never commit actual credentials or JWT secrets.

### Start infrastructure (MySQL and Redis)

```bash
docker compose up -d mysql redis
docker compose ps
```

These service names follow the lesson configuration; check `docker compose config --services` against your local Compose file.

### Apply database migrations

```bash
python -m alembic upgrade head
```

### Start the application

```bash
python -m uvicorn backend.main:app --reload
```

### Start background processes locally

Use a separate PowerShell terminal for each process. Activate `.venv` and set `REDIS_URL` in each terminal. The database configuration must match your existing `.env` and session settings.

```powershell
.\.venv\Scripts\Activate.ps1
$env:REDIS_URL="redis://localhost:6379/0"
$env:AI_PROVIDER="mock"
```

| Process | Command |
|---|---|
| API | `python -m uvicorn backend.main:app --reload` |
| Persistent worker | `python -m backend.workers.persistent_job_worker` |
| Outbox publisher | `python -m backend.workers.outbox_publisher` |
| Retry scheduler | `python -m backend.workers.retry_scheduler` |
| Recovery worker | `python -m backend.workers.job_recovery_worker` |

For additional local workers, set a distinct `WORKER_METRICS_PORT` (e.g. 9102) before starting each process. Keep publisher, scheduler and recovery at one replica each for this implementation.

### Configuration

| Variable | Local default / example | Purpose |
|---|---|---|
| `JWT_SECRET_KEY` | Generate a secret | Authentication signing |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection |
| `AI_PROVIDER` | `mock` | Worker AI provider |
| `MAX_OUTSTANDING_JOBS` | `1000` | Soft admission limit |
| `WORKER_METRICS_PORT` | `9101` | Worker metrics port |
| `WORKER_METRICS_HOST` | `127.0.0.1` | Metrics bind address |
| `AWS_REGION` / `BEDROCK_MODEL_ID` | Not needed locally | Deferred live inference configuration |

### Containerized workers

After confirming the Dockerfile, database environment, service names and migrations, stop manually running background processes before starting their Compose equivalents:

```powershell
docker compose config
docker compose build
docker compose up -d --scale job-worker=3
docker compose logs -f job-worker
```

The lesson Compose services are `job-worker`, `outbox-publisher`, `retry-scheduler` and `job-recovery`. Inside containers use service DNS names, not localhost, for MySQL and Redis. Configure readiness checks and keep metrics private. Do not assign a fixed container name to scalable workers.

## API Documentation

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Health check: http://127.0.0.1:8000/health
- Readiness check: http://127.0.0.1:8000/health/ready

## API Endpoints

| Method | Endpoint | Permission |
|---|---|---|
| POST | /api/v1/auth/login | Public |
| POST | /api/v1/auth/refresh | Refresh token |
| POST | /api/v1/auth/logout | Refresh token |
| GET | /api/v1/auth/me | Authenticated |
| GET | /api/v1/incidents | Incident read |
| GET | /api/v1/incidents/search | Incident read |
| GET | /api/v1/incidents/{id} | Incident read |
| POST | /api/v1/incidents | Incident create |
| PATCH | /api/v1/incidents/{id} | Incident update |
| DELETE | /api/v1/incidents/{id} | Incident delete |
| POST | /api/v1/incidents/{id}/analyze | Incident analyze |
| POST | /api/v1/analysis/incidents | Incident analyze |

Public registration is intentionally disabled until secure organization onboarding is implemented. Local test users must be provisioned through the internal user service.

### Background job demo endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /api/v1/demo/background-jobs | In-process demonstration |
| GET | /api/v1/demo/background-jobs/{job_id} | In-memory status |
| POST | /api/v1/demo/redis-jobs | Redis-backed demonstration |
| GET | /api/v1/demo/redis-jobs/queue-depth | Redis queue depth |
| GET | /api/v1/demo/redis-jobs/{job_id} | Redis-backed status |
| POST | /api/v1/demo/persistent-jobs | Durable incident analysis submission |
| GET | /api/v1/demo/persistent-jobs/queue-depth | Ready, delayed, DLQ and unpublished event counts |
| GET | /api/v1/demo/persistent-jobs/{job_id} | Durable job status and result |

The persistent endpoint is the final module implementation; earlier demo endpoints are retained for comparison. Demo endpoints are not public production APIs.

### Submit and retrieve an AI analysis job

```powershell
$url = "http://127.0.0.1:8000/api/v1/demo/persistent-jobs"
$headers = @{ "Idempotency-Key" = [guid]::NewGuid().ToString() }
$body = @{
    title = "Payment API latency increased"
    description = "Synthetic incident: payment API latency increased after deployment."
    affected_service = "payment-service"
    severity = "high"
} | ConvertTo-Json
$job = Invoke-RestMethod -Method Post -Uri $url -Headers $headers -ContentType "application/json" -Body $body
$status = Invoke-RestMethod -Method Get -Uri "$url/$($job.job_id)"
$status
```

Repeat the GET until the job reaches a terminal state. When completed, decode the JSON result:

```powershell
$status.result | ConvertFrom-Json | ConvertTo-Json -Depth 10
```

Repeat the same POST with the same key and body to retrieve the original job. Changing the body while reusing the key produces HTTP 409. New jobs return HTTP 202; terminal idempotent replays return HTTP 200. Capacity rejection returns HTTP 503 with `Retry-After`. Invalid request bodies return HTTP 422.

## Role-Based Access Control

| Operation | ADMIN | ENGINEER | VIEWER |
|---|---|---|---|
| Read incidents | Yes | Yes | Yes |
| Create incidents | Yes | Yes | No |
| Update incidents | Yes | Yes | No |
| Delete incidents | Yes | No | No |
| AI analysis | Yes | Yes | No |

All protected incident operations are scoped to the authenticated user's organization. This does not extend to the learning-only background job demo routes.

## Background Job Reliability Design

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> running: atomic claim
    running --> completed: owned completion
    running --> retry_scheduled: transient failure
    retry_scheduled --> pending: due retry and outbox
    running --> pending: expired lease recovery
    running --> failed: permanent failure or exhausted attempts
    completed --> [*]
    failed --> [*]
```

| Mechanism | Implementation |
|---|---|
| Durable acceptance | Job and outbox event committed in one MySQL transaction |
| Publication | Independent publisher sends job metadata to Redis; duplicates are possible |
| Claim | Conditional update from pending to running; increments attempt count |
| Retry | Maximum four attempts by default, exponential backoff with jitter (2s base, 60s cap) |
| Delayed delivery | Redis sorted set plus database reconciliation |
| Ownership | UUID execution token and 60-second lease |
| Heartbeat | Renew lease every 15 seconds using a separate database session |
| Recovery | Poll expired leases and stale pending jobs every 5 seconds |
| Failure | Durable failed status; best-effort Redis DLQ notification |
| Admission | Soft limit based on outstanding MySQL jobs |

Redis keys for the persistent demo:

- `incidenthub:jobs:persistent:pending` — ready list
- `incidenthub:jobs:persistent:delayed` — delayed sorted set
- `incidenthub:jobs:persistent:dead-letter` — failure notification list

MySQL tables: `background_jobs` (input, state, attempts, ownership and result) and `job_outbox` (publication events). Redis messages contain job metadata, not incident descriptions. The design supports duplicate-tolerant recovery, not exactly-once external inference. A destructive `BRPOP` can lose a message; database reconciliation is the fallback.

## Observability

- API metrics: http://127.0.0.1:8000/metrics/
- Worker metrics: http://127.0.0.1:9101/metrics (per process)
- Queue metrics: `/api/v1/demo/persistent-jobs/queue-depth`
- Structured worker logs correlate execution using job ID and worker ID.

| Prometheus metric | Meaning |
|---|---|
| `incidenthub_jobs_submitted_total` | New durable submissions |
| `incidenthub_job_executions_total` | Execution outcomes |
| `incidenthub_job_execution_duration_seconds` | Execution latency histogram |
| `incidenthub_active_jobs` | Active executions in a process |
| `incidenthub_ai_tokens_total` | Reported successful inference tokens |
| `incidenthub_jobs_rejected_total` | Admission rejections |

Scrape each process separately. Prometheus/Grafana deployment, full tracing, queue age exporters and alert rules remain future work. Avoid job IDs as metric labels and do not log sensitive incident content or ownership tokens.

## Testing

Run unit and API tests:

```bash
python -m pytest
```

Database integration tests require a separate local MySQL database named `incidenthub_test`, appropriate database permissions and applied Alembic migrations.

```bash
python -m pytest -m database
```

Run the complete test suite with coverage:

```bash
python -m pytest -m "database or not database" --cov=backend --cov-report=term-missing
```

### Background job regression tests

```powershell
python -m pytest tests/test_background_job_repository.py tests/test_persistent_job_service.py -v
python -m pytest tests/test_ai_analysis.py tests/test_bedrock_provider.py -v
python -m pytest tests/test_job_heartbeat.py tests/test_job_backpressure.py -v
python -m pytest tests/ -v
```

Bedrock unit tests mock the SDK and do not require AWS credentials. SQLite repository tests do not prove MySQL concurrency behaviour. Validate long-running lease renewal, worker termination and recovery, duplicate submission, publisher outage, retry exhaustion and capacity rejection locally. No test pass count is asserted in this document.

## Proposed AWS Deployment

| Local component | Proposed AWS equivalent |
|---|---|
| API and worker containers | ECS Fargate, ECR, Application Load Balancer |
| MySQL | RDS MySQL Multi-AZ |
| Redis | ElastiCache |
| Job transport | Evaluate SQS with visibility timeout and acknowledgements |
| Logs and metrics | CloudWatch / Managed Prometheus |
| Credentials | IAM task roles and Secrets Manager |
| AI provider | Amazon Bedrock (extended learning) |

This is a design proposal, not a deployed environment.

## Release History

### v0.5.0 — Background Jobs & Asynchronous Processing (target)
- In-process jobs, Redis queues and independent workers
- MySQL persistence and atomic lifecycle transitions
- Retries, exponential backoff, jitter and dead-letter notifications
- Idempotency, transactional outbox, execution leases and recovery
- Structured mock AI analysis and provider abstraction
- Heartbeats, graceful shutdown, metrics, soft backpressure and worker scaling
- Bedrock adapter prepared; live integration deferred

### v0.4.0 — Redis Integration (learning milestone)
- Redis fundamentals and Docker setup
- Caching, TTL and distributed rate limiting
- Atomic counters and Lua-based rate limiting

Release tags and local validation should be confirmed against Git history.


### v0.3.0 — Authentication & Security
- JWT authentication and session management
- Refresh token rotation
- Role-Based Access Control
- Multi-tenant architecture
- API security middleware
- Security regression tests

### v0.2.0 — Database Persistence
- MySQL and SQLAlchemy integration
- Alembic migrations
- Repository and Unit of Work patterns
- Database indexing and optimistic locking
- Pagination and integration testing

### v0.1.0 — Backend Foundation
- Python OOP and SOLID principles
- FastAPI REST APIs
- Service and repository architecture
- Mock AI provider
- Initial automated testing

## Upcoming Roadmap

- Kafka event-driven architecture
- Elasticsearch / OpenSearch integration
- Extended learning: live AWS Bedrock and LLM integration
- Retrieval-Augmented Generation (RAG)
- Agentic AI and human-in-the-loop workflows
- Node.js and TypeScript microservices
- React and TypeScript dashboard
- AWS deployment and CI/CD
- Distributed observability

## Current Limitations

This project is an enterprise-oriented learning implementation and is not production-ready.

- AI analysis currently uses a mock provider.
- Redis rate limiting requires a shared compatible Redis deployment; verify Lua support.
- Demo job APIs lack tenant isolation and authorization.
- Redis destructive dequeue relies on database recovery; stale messages can claim later pending attempts.
- Outbox publication can duplicate messages; publisher, scheduler and recovery are currently single-replica processes.
- DLQ notifications are best effort; soft admission limits can be exceeded concurrently.
- Heartbeats do not cancel hung provider calls; clock synchronization and bounded execution need further hardening.
- Retention, archival, generation-aware retry messages and atomic quotas are pending.
- Real Bedrock invocation, IAM configuration and model evaluation are deferred.
- Logout revokes refresh tokens but does not immediately invalidate existing access tokens.
- Refresh token concurrency requires further hardening.
- Tenant isolation is enforced at the application layer.
- Secure organization onboarding is pending.
- Security event logs are not a compliance-grade audit trail.
- Additional security and end-to-end integration testing is required.

## Author

**Ratnakeerti Patil**

Software Engineering | Backend Architecture | Distributed Systems | Cloud & AI Engineering

GitHub: https://github.com/ratnakeerti