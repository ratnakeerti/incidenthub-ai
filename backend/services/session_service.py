
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from backend.core.config import get_settings

from backend.core.security import (
    generate_refresh_token,
    hash_refresh_token,
    create_access_token
)

from backend.core.exceptions import (
    InvalidRefreshTokenError
)

from backend.repositories.refresh_token_repository import (
    RefreshTokenRepository
)

from backend.repositories.user_repository import (
    UserRepository
)
from backend.db.unit_of_work import UnitOfWork
from backend.core.audit import audit_event

class SessionService:

    def __init__(
        self,
        repository: RefreshTokenRepository,
        user_repository: UserRepository,
        unit_of_work: UnitOfWork
    ):

        self.repository = repository
        self.user_repository = user_repository
        self.unit_of_work = unit_of_work

    @staticmethod
    def _now() -> datetime:

        return datetime.now(
            timezone.utc
        ).replace(tzinfo=None)

    def _issue_tokens(
        self,
        user_id: int,
        family_id: str,
        expires_at: datetime
    ) -> dict:

        settings = get_settings()

        refresh_token = generate_refresh_token()

        self.repository.add(
            user_id=user_id,
            token_hash=hash_refresh_token(
                refresh_token
            ),
            family_id=family_id,
            expires_at=expires_at
        )

        return {
            "access_token": create_access_token(
                user_id
            ),
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": (
                settings.jwt_access_token_expire_minutes
                * 60
            )
        }

    def create_session(self, user_id: int) -> dict:

        settings = get_settings()

        expires_at = self._now() + timedelta(
            days=settings.jwt_refresh_token_expire_days
        )

        try:

            tokens = self._issue_tokens(
                user_id=user_id,
                family_id=str(uuid4()),
                expires_at=expires_at
            )

            self.unit_of_work.commit()

            return tokens

        except Exception:

            self.unit_of_work.rollback()

            raise

    def refresh(self, refresh_token: str) -> dict:

        now = self._now()

        try:

            token = self.repository.get_for_update(
                hash_refresh_token(refresh_token)
            )

            if token is None:

                raise InvalidRefreshTokenError()

            if token.revoked_at is not None:

                self.repository.revoke_family(
                    token.family_id,
                    now
                )

                self.unit_of_work.commit()

                raise InvalidRefreshTokenError()

            if token.expires_at <= now:

                raise InvalidRefreshTokenError()

            user = self.user_repository.get_by_id(
                token.user_id
            )

            if user is None or not user.is_active:

                raise InvalidRefreshTokenError()

            self.repository.revoke(token, now)

            tokens = self._issue_tokens(
                user_id=token.user_id,
                family_id=token.family_id,
                expires_at=token.expires_at
            )

            self.unit_of_work.commit()

            return tokens

        except Exception:

            self.unit_of_work.rollback()

            raise

    def logout(self, refresh_token: str) -> None:

        try:

            token = self.repository.get_for_update(
                hash_refresh_token(refresh_token)
            )

            if token is not None:

                self.repository.revoke_family(
                    token.family_id,
                    self._now()
                )

            self.unit_of_work.commit()
            audit_event(
                event="refresh_token_reuse",
                user_id=token.user_id
            )
        except Exception:

            self.unit_of_work.rollback()

            raise
