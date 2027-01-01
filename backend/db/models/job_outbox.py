
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Index,
    Integer,
    String,
    Text,
    func,
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from backend.db.base import Base


class JobOutbox(Base):

    __tablename__ = "job_outbox"

    event_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
    )

    job_id: Mapped[str] = mapped_column(
        String(36),
        nullable=False,
        index=True,
    )

    payload: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
    )

    published_at: Mapped[datetime | None] = (
        mapped_column(
            DateTime,
            nullable=True,
        )
    )

    publish_attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    __table_args__ = (
        Index(
            "ix_job_outbox_pending",
            "published_at",
            "created_at",
        ),
    )
