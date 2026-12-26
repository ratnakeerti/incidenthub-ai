
from unittest.mock import Mock

import pytest

from backend.models.user import User, UserRole
from backend.services.user_service import UserService
from backend.repositories.user_repository import (
    UserRepository
)
from backend.db.unit_of_work import UnitOfWork
from backend.core.security import verify_password
from backend.core.exceptions import DuplicateUserError
from backend.models.user_credentials import UserCredentials

from backend.core.security import (
    hash_password,
    decode_access_token
)

from backend.core.exceptions import InvalidCredentialsError
from backend.services.session_service import SessionService
from backend.core.security import create_access_token

@pytest.fixture
def user_service():

    repository = Mock(spec=UserRepository)

    unit_of_work = Mock(spec=UnitOfWork)

    session_service = Mock(spec=SessionService)

    session_service.create_session.return_value = {
        "access_token": create_access_token(101, "11111111-1111-4111-8111-111111111111"),
        "refresh_token": "mock-refresh-token",
        "token_type": "bearer",
        "expires_in": 900
    }

    service = UserService(
        repository,
        unit_of_work,
        session_service
    )

    return service, repository, unit_of_work


def test_register_user(user_service):

    service, repository, uow = user_service

    repository.add.return_value = User(
        user_id=1,
        email="engineer@example.com",
        full_name="Test Engineer"
    )

    result = service.register(
        "Engineer@example.com",
        "Test Engineer",
        "ExamplePassword@123"
    )

    user, hashed = repository.add.call_args.args

    assert user.email == "engineer@example.com"

    assert user.role == UserRole.VIEWER

    assert verify_password(
        "ExamplePassword@123",
        hashed
    )

    assert result.user_id == 1

    uow.commit.assert_called_once()

    uow.rollback.assert_not_called()


def test_duplicate_registration(user_service):

    service, repository, uow = user_service

    repository.add.side_effect = DuplicateUserError()

    with pytest.raises(DuplicateUserError):

        service.register(
            "engineer@example.com",
            "Test Engineer",
            "ExamplePassword@123"
        )

    uow.rollback.assert_called_once()

    uow.commit.assert_not_called()


def test_successful_login(user_service):

    service, repository, uow = user_service

    repository.get_credentials_by_email.return_value = (
        UserCredentials(
            user=User(
                user_id=101,
                email="engineer@example.com",
                full_name="Test Engineer"
            ),
            password_hash=hash_password(
                "ExamplePassword@123"
            )
        )
    )

    result = service.login(
        "engineer@example.com",
        "ExamplePassword@123"
    )

    payload = decode_access_token(
        result["access_token"]
    )

    assert payload["sub"] == "101"

    assert result["token_type"] == "bearer"

    uow.rollback.assert_called_once()

    assert result["refresh_token"] == "mock-refresh-token"
    service.session_service.create_session.assert_called_once_with(
        101
    )

def test_login_invalid_password(user_service):

    service, repository, uow = user_service

    repository.get_credentials_by_email.return_value = (
        UserCredentials(
            user=User(
                user_id=101,
                email="engineer@example.com",
                full_name="Test Engineer"
            ),
            password_hash=hash_password(
                "ExamplePassword@123"
            )
        )
    )

    with pytest.raises(InvalidCredentialsError):

        service.login(
            "engineer@example.com",
            "incorrect-password"
        )

def test_login_unknown_user(user_service):

    service, repository, uow = user_service

    repository.get_credentials_by_email.return_value = None

    with pytest.raises(InvalidCredentialsError):

        service.login(
            "unknown@example.com",
            "ExamplePassword@123"
        )

def test_login_inactive_user(user_service):

    service, repository, uow = user_service

    repository.get_credentials_by_email.return_value = (
        UserCredentials(
            user=User(
                user_id=101,
                email="engineer@example.com",
                full_name="Test Engineer",
                is_active=False
            ),
            password_hash=hash_password(
                "ExamplePassword@123"
            )
        )
    )

    with pytest.raises(InvalidCredentialsError):

        service.login(
            "engineer@example.com",
            "ExamplePassword@123"
        )