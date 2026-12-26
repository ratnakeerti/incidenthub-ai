
from fastapi import Depends
from sqlalchemy.orm import Session

from backend.db.session import get_db
from backend.core.redis_client import get_resilient_redis_client
from backend.repositories.refresh_token_repository import RefreshTokenRepository
from backend.services.session_revocation_cache import SessionRevocationCache

from backend.db.unit_of_work import (
    UnitOfWork,
    SQLAlchemyUnitOfWork
)

from backend.repositories.user_repository import (
    UserRepository
)

from backend.repositories.mysql_user_repository import (
    MySQLUserRepository
)


def get_unit_of_work(
    db: Session = Depends(get_db)
) -> UnitOfWork:

    return SQLAlchemyUnitOfWork(db)


def get_user_repository(
    db: Session = Depends(get_db)
) -> UserRepository:

    return MySQLUserRepository(db)


def get_refresh_token_repository(
    db: Session = Depends(get_db),
) -> RefreshTokenRepository:
    return RefreshTokenRepository(db)


def get_session_revocation_cache() -> SessionRevocationCache:
    return SessionRevocationCache(get_resilient_redis_client("session_revocation"))
