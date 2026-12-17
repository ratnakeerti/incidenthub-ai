
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from backend.db.session import get_db
from backend.db.unit_of_work import (
    UnitOfWork,
    SQLAlchemyUnitOfWork
)
from backend.repositories.incident_repository import (
    IncidentRepository
)
from backend.repositories.mysql_incident_repository import (
    MySQLIncidentRepository
)
from backend.services.notification import (
    Notifier,
    SlackNotifier
)
from backend.services.ai_provider import (
    AIProvider,
    MockAIProvider
)
from backend.services.incident_service import IncidentService


notifier = SlackNotifier()
ai_provider = MockAIProvider()


def get_repository(
    db: Session = Depends(get_db)
) -> IncidentRepository:

    return MySQLIncidentRepository(db)


def get_unit_of_work(
    db: Session = Depends(get_db)
) -> UnitOfWork:

    return SQLAlchemyUnitOfWork(db)


def get_notifier() -> Notifier:
    return notifier


def get_ai_provider() -> AIProvider:
    return ai_provider


def get_incident_service(
    repository: IncidentRepository = Depends(get_repository),
    notifier: Notifier = Depends(get_notifier),
    ai_provider: AIProvider = Depends(get_ai_provider),
    unit_of_work: UnitOfWork = Depends(get_unit_of_work)
) -> IncidentService:

    return IncidentService(
        repository=repository,
        notifier=notifier,
        ai_provider=ai_provider,
        unit_of_work=unit_of_work
    )


IncidentServiceDep = Annotated[
    IncidentService,
    Depends(get_incident_service)
]
