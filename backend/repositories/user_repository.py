from abc import ABC, abstractmethod

from backend.models.user import User
from backend.models.user_credentials import UserCredentials

class UserRepository(ABC):

    @abstractmethod
    def add(
        self,
        user: User,
        password_hash: str
    ) -> User:
        pass

    @abstractmethod
    def get_by_email(
        self,
        email: str
    ) -> User | None:
        pass

    @abstractmethod
    def get_by_id(
        self,
        user_id: int
    ) -> User | None:
        pass

    @abstractmethod
    def get_credentials_by_email(
        self,
        email: str
    ) -> UserCredentials | None:
        pass

    @abstractmethod
    def is_organization_active(
        self,
        organization_id: int
    ) -> bool:
        pass