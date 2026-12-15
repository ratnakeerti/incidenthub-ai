
from fastapi import Depends
from typing import Annotated

from backend.repositories.incident_repository import (
    IncidentRepository,
    InMemoryIncidentRepository
)
from backend.services.notification import (
    Notifier,
    SlackNotifier
)
from backend.services.ai_provider import (
    AIProvider,
    MockAIProvider
)
from backend.services.incident_service import (
    IncidentService
)


repository = InMemoryIncidentRepository()
notifier = SlackNotifier()
ai_provider = MockAIProvider()


def get_repository() -> IncidentRepository:
    return repository


def get_notifier() -> Notifier:
    return notifier


def get_ai_provider() -> AIProvider:
    return ai_provider


def get_incident_service(
    repository: IncidentRepository = Depends(get_repository),
    notifier: Notifier = Depends(get_notifier),
    ai_provider: AIProvider = Depends(get_ai_provider)
) -> IncidentService:

    return IncidentService(
        repository=repository,
        notifier=notifier,
        ai_provider=ai_provider
    )

IncidentServiceDep = Annotated[
    IncidentService,
    Depends(get_incident_service)
]