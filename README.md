# IncidentHub AI

An evolving AI-powered incident management platform designed to demonstrate enterprise backend engineering, clean architecture, distributed systems and intelligent incident analysis.

## Project Overview

IncidentHub AI aims to streamline incident management, automate critical notifications and provide AI-assisted incident analysis and root cause recommendations.

## Current Features

- REST APIs for incident management
- Incident severity and lifecycle management
- Request and response validation using Pydantic
- Repository and service-layer architecture
- SOLID principles and dependency injection
- In-memory incident persistence
- Simulated notification providers
- Mock AI analysis provider
- Unit testing with pytest
- Interactive Swagger API documentation

## Technology Stack

**Backend:** Python, FastAPI, Pydantic

**Architecture:** SOLID, Repository Pattern, Dependency Injection, Layered Architecture

**Testing:** pytest, unittest.mock

## Current Architecture

```mermaid
flowchart TD
    A[REST API - FastAPI] --> B[Incident Service]
    B --> C[Repository Interface]
    B --> D[Notification Interface]
    B --> E[AI Provider Interface]
    C --> F[In-Memory Repository]
    D --> G[Mock Notifications]
    E --> H[Mock AI Provider]
```

## Getting Started

### Install dependencies

```bash
python -m venv .venv
python -m pip install -r requirements.txt
```

Activate the virtual environment before installing dependencies.

### Run the application

```bash
python -m uvicorn backend.main:app --reload
```

### API Documentation

http://127.0.0.1:8000/docs

### Run tests

```bash
python -m pytest -v
```

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | /health | Application health check |
| POST | /incidents | Create an incident |
| GET | /incidents | Retrieve all incidents |
| GET | /incidents/{id} | Retrieve an incident |
| PATCH | /incidents/{id} | Update an incident |
| DELETE | /incidents/{id} | Delete an incident |

## Development Roadmap

- [x] Python domain modelling
- [x] SOLID principles and design patterns
- [x] Repository and service layers
- [x] FastAPI integration
- [x] REST API CRUD operations
- [ ] Centralized exception handling
- [ ] MySQL and SQLAlchemy integration
- [ ] Authentication and authorization
- [ ] Docker containerization
- [ ] Kafka event-driven processing
- [ ] Real LLM integration and AI-assisted RCA
- [ ] Elasticsearch incident search
- [ ] React and TypeScript dashboard
- [ ] AWS deployment
- [ ] CI/CD and observability

## Project Status

Actively under development. The current version uses in-memory persistence and simulated AI and notification providers. Production integrations are planned as subsequent milestones.