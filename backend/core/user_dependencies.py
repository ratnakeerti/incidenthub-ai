
from fastapi import Depends
from sqlalchemy.orm import Session

from backend.db.session import get_db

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
