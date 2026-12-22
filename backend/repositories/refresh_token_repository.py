
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.db.models.refresh_token import (
    RefreshTokenModel
)


class RefreshTokenRepository:

    def __init__(self, db: Session):

        self.db = db

    def add(
        self,
        user_id: int,
        token_hash: str,
        family_id: str,
        expires_at: datetime
    ) -> None:

        model = RefreshTokenModel(
            user_id=user_id,
            token_hash=token_hash,
            family_id=family_id,
            expires_at=expires_at
        )

        self.db.add(model)

        self.db.flush()

    def get_for_update(
        self,
        token_hash: str
    ) -> RefreshTokenModel | None:

        stmt = (
            select(RefreshTokenModel)
            .where(
                RefreshTokenModel.token_hash
                == token_hash
            )
            .with_for_update()
        )

        return self.db.scalar(stmt)

    def revoke(
        self,
        token: RefreshTokenModel,
        revoked_at: datetime
    ) -> None:

        token.revoked_at = revoked_at

        self.db.flush()

    def revoke_family(
        self,
        family_id: str,
        revoked_at: datetime
    ) -> None:

        stmt = (
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.family_id
                == family_id,
                RefreshTokenModel.revoked_at.is_(None)
            )
            .values(revoked_at=revoked_at)
        )

        self.db.execute(stmt)
