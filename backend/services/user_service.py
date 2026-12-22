from backend.models.user import User, UserRole

from backend.repositories.user_repository import (
    UserRepository
)

from backend.db.unit_of_work import UnitOfWork
from backend.core.security import hash_password
from backend.core.security import (
    verify_password   
)

from backend.core.exceptions import InvalidCredentialsError
from backend.services.session_service import SessionService
from backend.core.audit import audit_event

class UserService:

    def __init__(
        self,
        repository: UserRepository,
        unit_of_work: UnitOfWork,
        session_service: SessionService | None = None
    ):

        self.repository = repository
        self.unit_of_work = unit_of_work
        self.session_service = session_service

    def register(
        self,
        email: str,
        full_name: str,
        password: str
    ) -> User:

        email = email.strip().lower()

        password_hash = hash_password(password)

        user = User(
            email=email,
            full_name=full_name.strip(),
            role=UserRole.VIEWER,
            is_active=True
        )

        try:

            created_user = self.repository.add(
                user,
                password_hash
            )

            self.unit_of_work.commit()

            return created_user

        except Exception:

            self.unit_of_work.rollback()

            raise

    
    def login(
        self,
        email: str,
        password: str
    ) -> dict:

        email = email.strip().lower()

        try:

            credentials = (
                self.repository.get_credentials_by_email(
                    email
                )
            )

        finally:

            self.unit_of_work.rollback()

        stored_hash = (
            credentials.password_hash
            if credentials is not None
            else DUMMY_PASSWORD_HASH
        )

        password_valid = verify_password(
            password,
            stored_hash
        )

        if (
            credentials is None
            or not password_valid
            or not credentials.user.is_active
        ):
            audit_event(event="login_failed")
            raise InvalidCredentialsError()

        if self.session_service is None:

            raise RuntimeError(
                "Session service is not configured"
            )

        tokens = self.session_service.create_session(
            credentials.user.user_id
        )

        audit_event(
            event="login_success",
            user_id=credentials.user.user_id,
            organization_id=credentials.user.organization_id
        )

        return tokens

DUMMY_PASSWORD_HASH = hash_password(
    "dummy-password-not-used-for-authentication"
)