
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
from backend.repositories.user_repository import (
    UserRepository
)

from backend.repositories.mysql_user_repository import (
    MySQLUserRepository
)

from backend.services.user_service import UserService
from backend.repositories.refresh_token_repository import (
    RefreshTokenRepository
)

from backend.services.session_service import SessionService
from backend.services.session_revocation_cache import SessionRevocationCache
from backend.core.user_dependencies import (
    get_user_repository,
    get_unit_of_work,
    get_refresh_token_repository,
    get_session_revocation_cache
)

from backend.core.auth import CurrentUserDep
import os
from functools import lru_cache

from backend.core.redis_client import get_resilient_redis_client
from backend.services.cache_service import CacheService
from backend.core.config import get_settings
from backend.core.kafka_client import (
    create_kafka_producer,
)
from backend.services.event_publisher import (
    EventPublisher,
)
from backend.services.kafka_producer import (
    KafkaEventProducer,
)

notifier = SlackNotifier()
ai_provider = MockAIProvider()


def get_repository(
    current_user: CurrentUserDep,
    db: Session = Depends(get_db)
) -> IncidentRepository:

    return MySQLIncidentRepository(
        db=db,
        organization_id=current_user.organization_id
    )


def get_notifier() -> Notifier:
    return notifier


def get_ai_provider() -> AIProvider:
    return ai_provider


@lru_cache(maxsize=1)
def get_cache_service() -> CacheService:

    return CacheService(
        redis_client=get_resilient_redis_client("incident_cache"),
        default_ttl=int(
            os.getenv("CACHE_TTL_SECONDS", "300")
        ),
        ttl_jitter_seconds=int(
            os.getenv("CACHE_TTL_JITTER_SECONDS", "30")
        ),
    )

@lru_cache(maxsize=1)
def _get_kafka_incident_publisher() -> KafkaEventProducer:
    settings = get_settings()
    producer = create_kafka_producer(
        settings
    )
    return KafkaEventProducer(
        producer=producer,
        topic=settings.kafka_incident_events_topic,
        flush_timeout_seconds=(
            settings
            .kafka_producer_flush_timeout_seconds
        ),
    )

def get_incident_event_publisher() -> EventPublisher | None:
    settings = get_settings()
    if not settings.kafka_incident_events_enabled:
        return None
    return _get_kafka_incident_publisher()

def get_incident_service(
    repository: IncidentRepository = Depends(
        get_repository
    ),
    notifier: Notifier = Depends(
        get_notifier
    ),
    ai_provider: AIProvider = Depends(
        get_ai_provider
    ),
    unit_of_work: UnitOfWork = Depends(
        get_unit_of_work
    ),
    cache_service: CacheService = Depends(
        get_cache_service
    ),
    event_publisher: EventPublisher | None = Depends(
        get_incident_event_publisher
    ),
) -> IncidentService:

    return IncidentService(
        repository=repository,
        notifier=notifier,
        ai_provider=ai_provider,
        unit_of_work=unit_of_work,
        cache_service=cache_service,
        event_publisher=event_publisher,
    )


IncidentServiceDep = Annotated[
    IncidentService,
    Depends(get_incident_service)
]



def get_session_service(
    repository: RefreshTokenRepository = Depends(
        get_refresh_token_repository
    ),
    user_repository: UserRepository = Depends(
        get_user_repository
    ),
    unit_of_work: UnitOfWork = Depends(
        get_unit_of_work
    ),
    revocation_cache: SessionRevocationCache = Depends(
        get_session_revocation_cache
    ),
) -> SessionService:

    return SessionService(
        repository=repository,
        user_repository=user_repository,
        unit_of_work=unit_of_work,
        revocation_cache=revocation_cache,
    )


SessionServiceDep = Annotated[
    SessionService,
    Depends(get_session_service)
]


def get_user_service(
    repository: UserRepository = Depends(
        get_user_repository
    ),
    unit_of_work: UnitOfWork = Depends(
        get_unit_of_work
    ),
    session_service: SessionService = Depends(
        get_session_service
    )
) -> UserService:

    return UserService(
        repository=repository,
        unit_of_work=unit_of_work,
        session_service=session_service
    )


UserServiceDep = Annotated[
    UserService,
    Depends(get_user_service)
]
