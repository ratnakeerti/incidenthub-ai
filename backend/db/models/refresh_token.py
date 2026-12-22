
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    String,
    DateTime,
    ForeignKey,
    Index,
    func
)

from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base


class RefreshTokenModel(Base):

    __tablename__ = "refresh_tokens"

    __table_args__ = (
        Index(
            "idx_refresh_tokens_user_id",
            "user_id"
        ),
        Index(
            "idx_refresh_tokens_family_id",
            "family_id"
        ),
        Index(
            "idx_refresh_tokens_expires_at",
            "expires_at"
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(
            "users.id",
            ondelete="CASCADE"
        ),
        nullable=False
    )

    token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False
    )

    family_id: Mapped[str] = mapped_column(
        String(36),
        nullable=False
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now()
    )
