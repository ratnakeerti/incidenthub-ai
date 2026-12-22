from dataclasses import dataclass, field

from backend.models.user import User

@dataclass(frozen=True)
class UserCredentials:

    user: User

    password_hash: str = field(repr=False)