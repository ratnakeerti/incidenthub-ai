# IncidentHub AI

An AI-powered, multi-tenant incident management platform built using Python, FastAPI and MySQL, designed to demonstrate enterprise backend architecture, security, scalability and AI integration.

**Current version:** v0.3.0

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
- Fixed-window rate limiting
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

- Python 3.10+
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

### Start MySQL

```bash
docker compose up -d
```

### Apply database migrations

```bash
python -m alembic upgrade head
```

### Start the application

```bash
python -m uvicorn backend.main:app --reload
```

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

## Role-Based Access Control

| Operation | ADMIN | ENGINEER | VIEWER |
|---|---|---|---|
| Read incidents | Yes | Yes | Yes |
| Create incidents | Yes | Yes | No |
| Update incidents | Yes | Yes | No |
| Delete incidents | Yes | No | No |
| AI analysis | Yes | Yes | No |

All incident operations are scoped to the authenticated user's organization.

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

## Release History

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

- Redis caching and distributed rate limiting
- Kafka event-driven architecture
- Elasticsearch / OpenSearch integration
- AWS Bedrock and LLM integration
- Retrieval-Augmented Generation (RAG)
- Agentic AI and human-in-the-loop workflows
- Node.js and TypeScript microservices
- React and TypeScript dashboard
- AWS deployment and CI/CD
- Distributed observability

## Current Limitations

This project is an enterprise-oriented learning implementation and is not production-ready.

- AI analysis currently uses a mock provider.
- Rate limiting is process-local.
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