
# IncidentHub AI

An AI-oriented incident management platform designed
using enterprise backend architecture, clean design
principles and scalable distributed system patterns.

## Project Overview

IncidentHub AI aims to streamline incident management,
automate incident analysis, prioritize critical issues
and provide actionable recommendations using AI.

The project is being developed incrementally toward
a production-oriented, cloud-native architecture.

## Current Features

- Incident lifecycle management
- RESTful CRUD APIs
- Request and response validation
- Persistent MySQL storage
- Repository and Unit of Work patterns
- Database schema migrations using Alembic
- Transaction management and rollback handling
- Database-enforced duplicate prevention
- Optimistic locking for concurrent updates
- Composite database indexes
- Connection pooling
- Pagination, filtering and sorting
- Dependency injection
- Centralized exception handling
- Asynchronous mock AI analysis
- Mock notification integration
- Application health and database readiness checks
- Unit, API and MySQL integration testing

## Technology Stack

| Category | Technologies |
|---|---|
| Language | Python |
| Backend | FastAPI, Pydantic |
| Database | MySQL 8.4 |
| ORM | SQLAlchemy 2.x |
| Database Driver | PyMySQL |
| Migrations | Alembic |
| Infrastructure | Docker Compose |
| Testing | Pytest, HTTPX, Pytest-Cov |
| Configuration | Pydantic Settings |
| API Documentation | Swagger, OpenAPI |

## Application Architecture

```mermaid
flowchart TD
    A[REST API Client] --> B[FastAPI Routers]
    B --> C[Pydantic Validation]
    C --> D[Incident Service]
    D --> E[Repository Interface]
    D --> F[Unit of Work]
    E --> G[MySQL Repository]
    G --> H[SQLAlchemy Session]
    F --> H
    H --> I[(MySQL)]
    D --> J[AI Provider Interface]
    D --> K[Notification Interface]
    J --> L[Mock AI Provider]
    K --> M[Mock Notification Provider]
    N[Alembic] --> I
```

## Architecture Principles

- SOLID principles
- Separation of concerns
- Dependency inversion
- Repository Pattern
- Unit of Work Pattern
- Data Mapper Pattern
- Dependency Injection
- Domain and persistence model separation
- Request-scoped database sessions
- Explicit transaction boundaries

## Project Structure

```text
incidenthub-ai/
├── alembic/
│   ├── versions/
│   └── env.py
├── backend/
│   ├── api/
│   │   ├── health.py
│   │   └── v1/
│   │       ├── router.py
│   │       ├── incidents.py
│   │       └── analysis.py
│   ├── core/
│   │   ├── config.py
│   │   ├── dependencies.py
│   │   ├── exceptions.py
│   │   └── exception_handlers.py
│   ├── db/
│   │   ├── models/
│   │   │   └── incident.py
│   │   ├── base.py
│   │   ├── session.py
│   │   └── unit_of_work.py
│   ├── models/
│   │   ├── incident.py
│   │   ├── incident_types.py
│   │   └── incident_query.py
│   ├── repositories/
│   │   ├── incident_repository.py
│   │   └── mysql_incident_repository.py
│   ├── schemas/
│   │   ├── incident.py
│   │   └── pagination.py
│   ├── services/
│   │   ├── incident_service.py
│   │   ├── notification.py
│   │   └── ai_provider.py
│   └── main.py
├── tests/
├── .env.example
├── .gitignore
├── alembic.ini
├── docker-compose.yml
├── pytest.ini
├── requirements.txt
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.10+
- Docker Desktop
- Docker Compose
- Git

### Clone Repository

```bash
git clone https://github.com/ratnakeerti/incidenthub-ai.git
cd incidenthub-ai
```

### Create Virtual Environment

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
source .venv/bin/activate
```

### Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### Environment Configuration

Windows:

```powershell
Copy-Item .env.example .env
```

Linux/macOS:

```bash
cp .env.example .env
```

Configure local MySQL credentials in the .env file.
Never commit real credentials to source control.

### Start MySQL

```bash
docker compose up -d
docker compose ps
```

### Apply Database Migrations

```bash
python -m alembic upgrade head
python -m alembic check
```

### Start Application

```bash
python -m uvicorn backend.main:app --reload
```

## API Documentation

- Swagger: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | /health | Application health |
| GET | /health/ready | Database readiness |
| POST | /api/v1/incidents | Create incident |
| GET | /api/v1/incidents | List incidents |
| GET | /api/v1/incidents/search | Paginated search |
| GET | /api/v1/incidents/{id} | Retrieve incident |
| PATCH | /api/v1/incidents/{id} | Update incident |
| DELETE | /api/v1/incidents/{id} | Delete incident |
| POST | /api/v1/incidents/{id}/analyze | Analyze incident |
| POST | /api/v1/analysis/incidents | Analyze incidents |

### Create Incident

```json
{
    "incident_id": 101,
    "title": "Production database outage",
    "severity": "P1"
}
```

### Search Incidents

```http
GET /api/v1/incidents/search?severity=P1&status=OPEN&page=1&page_size=20
```

### Pagination Response

```json
{
    "items": [
        {
            "id": 101,
            "title": "Production database outage",
            "severity": "P1",
            "status": "OPEN"
        }
    ],
    "total": 1,
    "page": 1,
    "page_size": 20,
    "total_pages": 1,
    "has_next": false,
    "has_previous": false
}
```

## Database Design

### Incidents Table

| Column | Type |
|---|---|
| id | BIGINT, Primary Key |
| title | VARCHAR(200) |
| description | TEXT, Nullable |
| severity | VARCHAR(2) |
| status | VARCHAR(20) |
| created_at | DATETIME |
| updated_at | DATETIME |
| version | INTEGER |

### Database Indexes

- Primary key on id
- Composite index on status, severity, created_at
- Composite index on severity, created_at
- Secondary index on created_at

### Database Reliability

- ACID transaction management
- Explicit commit and rollback
- Database-enforced uniqueness
- Optimistic concurrency control
- Connection pooling
- Database schema versioning
- Persistent Docker volumes

## Database Migrations

Generate a migration after modifying ORM models:

```bash
python -m alembic revision --autogenerate -m "description"
```

Review and apply:

```bash
python -m alembic upgrade head
```

Verify:

```bash
python -m alembic current
python -m alembic heads
python -m alembic check
```

## Automated Testing

### Unit and API Tests

```bash
python -m pytest
```

### Database Integration Tests

Create a dedicated local test database using
the MySQL root account:

```sql
CREATE DATABASE IF NOT EXISTS incidenthub_test;

GRANT ALL PRIVILEGES ON incidenthub_test.*
TO 'incidenthub_user'@'%';
```

Apply migrations to the test database.

Windows PowerShell:

```powershell
$env:MYSQL_DATABASE = "incidenthub_test"
python -m alembic upgrade head
Remove-Item Env:MYSQL_DATABASE
```

Linux/macOS:

```bash
MYSQL_DATABASE=incidenthub_test python -m alembic upgrade head
```

Run database tests:

```bash
python -m pytest -m database
```

### Test Coverage

```bash
python -m pytest -m "database or not database" --cov=backend --cov-report=term-missing
```

Database tests must only run against the dedicated
local test database.

## Development Roadmap

### Phase 1 - Backend Foundation

- [x] Python OOP and design patterns
- [x] FastAPI and REST APIs
- [x] Request validation
- [x] Dependency injection
- [x] Exception handling
- [x] Automated testing

### Phase 2 - Database Integration

- [x] MySQL and Docker Compose
- [x] SQLAlchemy ORM
- [x] Persistent repositories
- [x] Alembic migrations
- [x] Transaction management
- [x] Database indexing
- [x] Optimistic locking
- [x] Pagination and filtering
- [x] Database integration tests

### Phase 3 - Security

- [ ] User management
- [ ] Password hashing
- [ ] JWT authentication
- [ ] Role-based access control
- [ ] Multi-tenant authorization
- [ ] API security

### Phase 4 - Distributed Systems

- [ ] Redis caching
- [ ] Kafka event streaming
- [ ] Transactional Outbox Pattern
- [ ] Background workers
- [ ] Retry and dead-letter queues
- [ ] Idempotency

### Phase 5 - AI Integration

- [ ] LLM provider integration
- [ ] AI-powered incident summarization
- [ ] Root cause recommendations
- [ ] Retrieval-Augmented Generation (RAG)
- [ ] Agentic AI workflows
- [ ] AI evaluation and observability

### Phase 6 - Search and Frontend

- [ ] Elasticsearch integration
- [ ] React and TypeScript dashboard
- [ ] Advanced incident search
- [ ] Real-time notifications
- [ ] Analytics dashboard

### Phase 7 - Cloud and DevOps

- [ ] Application containerization
- [ ] AWS deployment
- [ ] CI/CD pipelines
- [ ] Infrastructure monitoring
- [ ] Load and performance testing

## Current Limitations

- AI analysis uses a mock provider.
- Notifications are simulated.
- Authentication and authorization are pending.
- Incident IDs are currently client supplied.
- Cursor-based pagination is not implemented.
- Legacy list and bulk analysis APIs are unbounded.
- Optimistic locking protects overlapping server-side
  transactions, not stale client-side updates.
- Reliable asynchronous event delivery is pending.

## Author

Ratnakeerti Patil

Software Engineering | Backend Architecture |
Distributed Systems | Cloud | AI Engineering

GitHub: https://github.com/ratnakeerti
