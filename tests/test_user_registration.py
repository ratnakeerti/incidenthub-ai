
from uuid import uuid4

import pytest

from sqlalchemy import select, delete

from backend.db.models.user import UserModel
from backend.db.unit_of_work import SQLAlchemyUnitOfWork

from backend.repositories.mysql_user_repository import (
    MySQLUserRepository
)

from backend.services.user_service import UserService
from backend.core.security import verify_password
from backend.core.exceptions import DuplicateUserError


@pytest.mark.database
def test_user_registration(test_session_factory):

    email = f"{uuid4().hex}@example.com"

    password = "ExamplePassword@123"

    try:

        with test_session_factory() as db:

            service = UserService(
                MySQLUserRepository(db),
                SQLAlchemyUnitOfWork(db)
            )

            user = service.register(
                email,
                "Integration Test",
                password
            )

            assert user.user_id is not None

            assert user.role.value == "VIEWER"

        with test_session_factory() as db:

            model = db.scalar(
                select(UserModel).where(
                    UserModel.email == email
                )
            )

            assert model is not None

            assert model.password_hash != password

            assert model.organization_id == user.organization_id

            assert verify_password(
                password,
                model.password_hash
            )

            service = UserService(
                MySQLUserRepository(db),
                SQLAlchemyUnitOfWork(db)
            )

            with pytest.raises(DuplicateUserError):

                service.register(
                    email,
                    "Duplicate User",
                    password
                )

    finally:

        with test_session_factory() as db:

            db.execute(
                delete(UserModel).where(
                    UserModel.email == email
                )
            )

            db.commit()
