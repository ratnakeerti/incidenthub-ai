
# IncidentHub AI

An evolving AI-powered incident management platform designed
to demonstrate enterprise software engineering, scalable
backend architecture, distributed systems and intelligent
incident analysis.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![Architecture](https://img.shields.io/badge/Architecture-Layered-blue)
![Testing](https://img.shields.io/badge/Testing-Pytest-green)
![Status](https://img.shields.io/badge/Status-In%20Development-orange)

## Project Overview

IncidentHub AI is designed to streamline incident management,
automate critical incident notifications and provide
AI-assisted incident analysis and root cause recommendations.

The project focuses on maintainability, extensibility,
testability, scalability and production-oriented engineering
practices.

## Current Features

- REST APIs for incident lifecycle management
- Incident creation, retrieval, update and deletion
- Incident severity classification (P1, P2, P3, P4)
- Incident resolution and reopening
- Object-oriented domain modelling
- Pydantic request and response validation
- Repository and service-layer architecture
- SOLID principles and dependency injection
- Centralized domain exception handling
- Standardized business error responses
- Modular FastAPI routers
- API versioning using /api/v1
- Asynchronous incident analysis
- Concurrent bulk incident analysis
- In-memory incident persistence
- Simulated notification providers
- Mock AI analysis provider
- Unit and API integration testing
- Pytest fixtures, mocking and parametrized tests
- Code coverage reporting
- Interactive Swagger API documentation

## Technology Stack

| Category | Technologies |
|---|---|
| Language | Python 3.10+ |
| Backend Framework | FastAPI |
| ASGI Server | Uvicorn |
| Data Validation | Pydantic |
| Concurrency | asyncio |
| Architecture | Layered Architecture, SOLID |
| Design Patterns | Repository, Dependency Injection |
| Testing | pytest, pytest-asyncio, unittest.mock |
| API Testing | FastAPI TestClient, HTTPX |
| Code Coverage | pytest-cov |
| Version Control | Git, GitHub |

## Architecture

```mermaid
flowchart TD
    A[REST API Client] --> B[FastAPI Application]
    B --> C[Versioned API Routers]
    B --> D[Centralized Exception Handlers]
    C --> E[Dependency Providers]
    E --> F[Incident Service]
    F --> G[Domain Models]
    F --> H[Repository Interface]
    F --> I[Notification Interface]
    F --> J[AI Provider Interface]
    H --> K[In-Memory Repository]
    I --> L[Simulated Notifications]
    J --> M[Mock AI Provider]
```

### Architectural Principles

- Separation of concerns
- Dependency inversion
- Loose coupling
- Single responsibility
- Interface-based abstractions
- Modular application structure
- Testability and extensibility

## Project Structure

```text
incidenthub-ai/
├── backend/
│   ├── __init__.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── health.py
│   │   └── v1/
│   │       ├── __init__.py
│   │       ├── router.py
│   │       ├── incidents.py
│   │       └── analysis.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── dependencies.py
│   │   ├── exceptions.py
│   │   └── exception_handlers.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── incident.py
│   │   └── incident_types.py
│   ├── repositories/
│   │   ├── __init__.py
│   │   └── incident_repository.py
│   ├── schemas/
│   │   ├── __init__.py
│   │   └── incident.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── incident_service.py
│   │   ├── notification.py
│   │   └── ai_provider.py
│   └── main.py
├── tests/
│   ├── conftest.py
│   ├── test_incident_model.py
│   ├── test_incident_service.py
│   ├── test_incident_api.py
│   └── test_async_analysis.py
├── .gitignore
├── pytest.ini
├── requirements.txt
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.10 or later
- Git
- pip

### Clone the Repository

```bash
git clone https://github.com/ratnakeerti/incidenthub-ai.git
cd incidenthub-ai
```

### Create a Virtual Environment

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux / macOS:

```bash
source .venv/bin/activate
```

### Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### Start the Application

```bash
python -m uvicorn backend.main:app --reload
```

Application:

http://127.0.0.1:8000

Swagger UI:

http://127.0.0.1:8000/docs

ReDoc:

http://127.0.0.1:8000/redoc

## API Endpoints

### Application and Health

| Method | Endpoint | Description |
|---|---|---|
| GET | / | Application information |
| GET | /health | Health check |

### Incident Management

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/v1/incidents | Retrieve all incidents |
| POST | /api/v1/incidents | Create an incident |
| GET | /api/v1/incidents/{id} | Retrieve an incident |
| PATCH | /api/v1/incidents/{id} | Update an incident |
| DELETE | /api/v1/incidents/{id} | Delete an incident |

### AI Analysis

| Method | Endpoint | Description |
|---|---|---|
| POST | /api/v1/incidents/{id}/analyze | Analyze an incident |
| POST | /api/v1/analysis/incidents | Analyze all incidents concurrently |

## Example API Request

### Create an Incident

POST /api/v1/incidents

```json
{
    "incident_id": 1,
    "title": "Database connection failure",
    "severity": "P1"
}
```

Response: HTTP 201 Created

```json
{
    "id": 1,
    "title": "Database connection failure",
    "severity": "P1",
    "status": "OPEN"
}
```

### Resolve an Incident

PATCH /api/v1/incidents/1

```json
{
    "status": "RESOLVED"
}
```

### Analyze an Incident

POST /api/v1/incidents/1/analyze

Example simulated response:

```json
{
    "incident_id": 1,
    "summary": "Database connection failure",
    "priority": "P1",
    "recommendation": "Investigate application logs"
}
```

## Exception Handling

Domain-specific exceptions are handled centrally to keep
business logic independent of HTTP response handling.

Example: HTTP 404 Not Found

```json
{
    "success": false,
    "error": {
        "code": "INCIDENT_NOT_FOUND",
        "message": "Incident 999 not found"
    }
}
```

### Supported HTTP Status Codes

| Status Code | Description |
|---|---|
| 200 | Successful request |
| 201 | Resource created |
| 204 | Resource deleted |
| 404 | Incident not found |
| 409 | Duplicate incident |
| 422 | Request validation failure |
| 500 | Internal server error |

Request validation errors currently use FastAPI's default
validation response format.

## Testing

The application includes automated tests for domain models,
service-layer business logic, API integration and
asynchronous AI analysis.

Testing techniques include:

- Unit testing
- API integration testing
- Dependency overrides
- Mocking external dependencies
- Pytest fixtures
- Parametrized testing
- Exception testing
- Asynchronous testing
- Code coverage reporting

### Run All Tests

```bash
python -m pytest
```

### Run Tests with Coverage

```bash
python -m pytest --cov=backend --cov-report=term-missing
```

### Generate HTML Coverage Report

```bash
python -m pytest --cov=backend --cov-report=html
```

The HTML report is generated in htmlcov/index.html.

## Development Roadmap

### Phase 1 - Backend Foundation

- [x] Python object-oriented programming
- [x] SOLID principles and design patterns
- [x] Domain modelling
- [x] Repository and service layers
- [x] FastAPI integration
- [x] REST API CRUD operations
- [x] Pydantic validation
- [x] Centralized exception handling
- [x] FastAPI dependency injection
- [x] Asynchronous programming
- [x] Modular routers and API versioning
- [x] Unit and API integration testing
- [x] Code coverage tooling

### Phase 2 - Database and Security

- [ ] MySQL database integration
- [ ] SQLAlchemy ORM
- [ ] Alembic database migrations
- [ ] Database transactions
- [ ] Connection pooling
- [ ] Pagination and filtering
- [ ] JWT authentication
- [ ] Role-based access control
- [ ] Redis caching

### Phase 3 - Distributed Systems

- [ ] Docker containerization
- [ ] Kafka event-driven architecture
- [ ] Background processing workers
- [ ] Retry and dead-letter queue strategies
- [ ] Idempotent event processing
- [ ] Transactional outbox pattern
- [ ] Rate limiting and circuit breakers

### Phase 4 - Artificial Intelligence

- [ ] Real LLM provider integration
- [ ] Structured AI responses
- [ ] AI-assisted incident classification
- [ ] Root cause analysis recommendations
- [ ] Prompt engineering
- [ ] Retrieval-augmented generation (RAG)
- [ ] AI response evaluation and guardrails
- [ ] Human-in-the-loop workflows

### Phase 5 - Search and Frontend

- [ ] Elasticsearch integration
- [ ] Incident search and filtering
- [ ] React and TypeScript dashboard
- [ ] Incident management interface
- [ ] AI analysis dashboard
- [ ] Operational metrics and reporting

### Phase 6 - Cloud and Production Readiness

- [ ] GitHub Actions CI/CD
- [ ] AWS deployment
- [ ] AWS RDS integration
- [ ] Structured logging
- [ ] Monitoring and distributed tracing
- [ ] Performance and resilience testing
- [ ] Security scanning
- [ ] Production deployment documentation

## Current Limitations

- Incident data is stored in memory and is lost on restart.
- Multiple application workers do not share incident data.
- AI analysis uses a simulated provider.
- Notification providers simulate message delivery.
- Authentication and authorization are not implemented.
- Duplicate incident checks are not atomic.
- Bulk AI analysis does not yet enforce concurrency limits.
- AI analysis results are not persisted.
- External processing failures are not yet handled through
  durable background jobs.

These limitations will be addressed in subsequent milestones.

## Project Status

Actively under development as a personal engineering
portfolio project.

The project follows an incremental development approach,
starting with a modular backend and progressively
introducing persistent storage, distributed processing,
artificial intelligence and cloud-native infrastructure.

## Author

Ratnakeerti Patil

Software Engineering | Backend Architecture |
Distributed Systems | Cloud | AI-Enabled Applications

GitHub: https://github.com/ratnakeerti
