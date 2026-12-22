
from dataclasses import dataclass
from enum import Enum


class UserRole(str, Enum):
    ADMIN = "ADMIN"
    ENGINEER = "ENGINEER"
    VIEWER = "VIEWER"


@dataclass
class User:
    email: str
    full_name: str
    role: UserRole = UserRole.VIEWER
    is_active: bool = True
    user_id: int | None = None
    organization_id: int = 1

    def activate(self) -> None:
        self.is_active = True

    def deactivate(self) -> None:
        self.is_active = False

    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN
