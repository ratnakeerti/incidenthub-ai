
from abc import ABC, abstractmethod

from sqlalchemy.orm import Session


class UnitOfWork(ABC):

    @abstractmethod
    def commit(self) -> None:
        pass

    @abstractmethod
    def rollback(self) -> None:
        pass


class SQLAlchemyUnitOfWork(UnitOfWork):

    def __init__(self, db: Session):
        self.db = db

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()


class InMemoryUnitOfWork(UnitOfWork):

    def commit(self) -> None:
        pass

    def rollback(self) -> None:
        pass
