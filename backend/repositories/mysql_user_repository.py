
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.models.user import User, UserRole
from backend.models.user_credentials import UserCredentials

from backend.db.models.user import UserModel
from backend.db.models.organization import OrganizationModel

from backend.repositories.user_repository import UserRepository

from backend.core.exceptions import DuplicateUserError


class MySQLUserRepository(UserRepository):

    def __init__(self, db: Session):

        self.db = db

    @staticmethod
    def _to_domain(model: UserModel) -> User:

        return User(
            user_id=model.id,
            email=model.email,
            full_name=model.full_name,
            role=UserRole(model.role),
            is_active=model.is_active,
            organization_id=model.organization_id
        )

    def add(
        self,
        user: User,
        password_hash: str
    ) -> User:

        model = UserModel(
            email=user.email,
            full_name=user.full_name,
            password_hash=password_hash,
            role=user.role.value,
            is_active=user.is_active,
            organization_id=user.organization_id
        )

        self.db.add(model)

        try:

            self.db.flush()

        except IntegrityError as exc:

            error_code = getattr(
                exc.orig,
                "args",
                (None,)
            )[0]

            if error_code == 1062:

                raise DuplicateUserError() from exc

            raise

        return self._to_domain(model)

    def get_by_email(
        self,
        email: str
    ) -> User | None:

        stmt = select(UserModel).where(
            UserModel.email == email
        )

        model = self.db.scalar(stmt)

        if model is None:

            return None

        return self._to_domain(model)

    def get_by_id(
        self,
        user_id: int
    ) -> User | None:

        model = self.db.get(
            UserModel,
            user_id
        )

        if model is None:

            return None

        return self._to_domain(model)

    def get_credentials_by_email(
        self,
        email: str
    ) -> UserCredentials | None:

        stmt = select(UserModel).where(
            UserModel.email == email
        )

        model = self.db.scalar(stmt)

        if model is None:

            return None

        return UserCredentials(
            user=self._to_domain(model),
            password_hash=model.password_hash
        )

    def is_organization_active(
        self,
        organization_id: int
    ) -> bool:

        stmt = select(
            OrganizationModel.is_active
        ).where(
            OrganizationModel.id == organization_id
        )

        return self.db.scalar(stmt) is True
