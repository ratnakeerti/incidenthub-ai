
from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from backend.db.base import Base
from sqlalchemy import Integer, text

def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(
        tzinfo=None
    )


class BackgroundJob(Base):

    __tablename__ = "background_jobs"

    __table_args__ = (
        Index(
            "ix_background_jobs_status_created_at",
            "status",
            "created_at",
        ),
        Index(
            "ix_background_jobs_status_next_retry_at",
            "status",
            "next_retry_at",
        ),
        Index(
            "ix_background_jobs_status_lease",
            "status",
            "lease_expires_at",
        ),
        Index(
            "ix_background_jobs_status_updated",
            "status",
            "updated_at",
        ),
        UniqueConstraint(
            "idempotency_key_hash",
            name="uq_background_jobs_idempotency_key",
        ),
    )

    job_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
    )

    job_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
    )

    result: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utc_now,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    attempt_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    max_attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=4,
        server_default=text("4"),
    )

    next_retry_at: Mapped[datetime | None] = (
        mapped_column(
            DateTime,
            nullable=True,
        )
    )

    idempotency_key_hash: Mapped[str | None] = (
        mapped_column(
            String(64),
            nullable=True,
        )
    )

    request_fingerprint: Mapped[str | None] = (
        mapped_column(
            String(64),
            nullable=True,
        )
    )

    worker_id: Mapped[str | None] = (
        mapped_column(
            String(128),
            nullable=True,
        )
    )

    execution_token: Mapped[str | None] = (
        mapped_column(
            String(36),
            nullable=True,
        )
    )

    lease_expires_at: Mapped[datetime | None] = (
        mapped_column(
            DateTime,
            nullable=True,
        )
    )

    input_payload: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

