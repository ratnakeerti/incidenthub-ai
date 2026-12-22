
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

from backend.services.session_service import SessionService

from backend.repositories.refresh_token_repository import (
    RefreshTokenRepository
)

from backend.repositories.user_repository import (
    UserRepository
)

from backend.db.unit_of_work import UnitOfWork

from backend.models.user import User

from backend.core.exceptions import InvalidRefreshTokenError

from backend.core.security import hash_refresh_token


@pytest.fixture
def session_service():

    repository = Mock(spec=RefreshTokenRepository)

    user_repository = Mock(spec=UserRepository)

    uow = Mock(spec=UnitOfWork)

    service = SessionService(
        repository,
        user_repository,
        uow
    )

    return service, repository, user_repository, uow


def test_create_session(session_service):

    service, repository, _, uow = session_service

    result = service.create_session(101)

    assert result["access_token"]

    assert result["refresh_token"]

    arguments = repository.add.call_args.kwargs

    assert arguments["token_hash"] == hash_refresh_token(
        result["refresh_token"]
    )

    uow.commit.assert_called_once()


def test_refresh_rotation(session_service):

    service, repository, users, uow = session_service

    token = Mock(
        user_id=101,
        family_id="test-family",
        revoked_at=None,
        expires_at=(
            datetime.now(timezone.utc)
            .replace(tzinfo=None)
            + timedelta(days=1)
        )
    )

    repository.get_for_update.return_value = token

    users.get_by_id.return_value = User(
        user_id=101,
        email="engineer@example.com",
        full_name="Test Engineer"
    )

    result = service.refresh("old-token")

    repository.revoke.assert_called_once()

    arguments = repository.add.call_args.kwargs

    assert arguments["family_id"] == "test-family"

    assert arguments["expires_at"] == token.expires_at

    assert result["refresh_token"] != "old-token"

    uow.commit.assert_called_once()


def test_revoked_token_reuse(session_service):

    service, repository, _, uow = session_service

    repository.get_for_update.return_value = Mock(
        family_id="test-family",
        revoked_at=datetime.now(timezone.utc)
    )

    with pytest.raises(InvalidRefreshTokenError):

        service.refresh("revoked-token")

    repository.revoke_family.assert_called_once()

    uow.commit.assert_called_once()

    repository.add.assert_not_called()


def test_unknown_refresh_token(session_service):

    service, repository, _, uow = session_service

    repository.get_for_update.return_value = None

    with pytest.raises(InvalidRefreshTokenError):

        service.refresh("unknown-token")

    uow.rollback.assert_called_once()

    uow.commit.assert_not_called()


def test_logout(session_service):

    service, repository, _, uow = session_service

    repository.get_for_update.return_value = Mock(
        family_id="test-family"
    )

    service.logout("refresh-token")

    repository.revoke_family.assert_called_once()

    uow.commit.assert_called_once()
