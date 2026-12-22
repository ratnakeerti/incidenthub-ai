
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    Integer,
    String,
    DateTime,
    CheckConstraint,
    func
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Index

from backend.db.base import Base
from sqlalchemy import Text

class IncidentModel(Base):

    __tablename__ = "incidents"

    
    __table_args__ = (
        CheckConstraint(
            "severity IN ('P1', 'P2', 'P3', 'P4')",
            name="chk_incident_severity"
        ),

        CheckConstraint(
            "status IN ('OPEN', 'RESOLVED')",
            name="chk_incident_status"
        ),

        Index(
            "idx_incidents_status_severity_created",
            "status",
            "severity",
            "created_at"
        ),

        Index(
            "idx_incidents_severity_created",
            "severity",
            "created_at"
        ),

        Index(
            "idx_incidents_created_at",
            "created_at"
        ),

        Index(
            "idx_incidents_org_created",
            "organization_id",
            "created_at"
        ),

        Index(
            "idx_incidents_org_status_severity_created",
            "organization_id",
            "status",
            "severity",
            "created_at"
        ),
    )


    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True
    )

    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False
    )

    severity: Mapped[str] = mapped_column(
        String(2),
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="OPEN"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now()
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
        onupdate=func.now()
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default="1"
    )

    organization_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("organizations.id"),
        nullable=False
    )
    __mapper_args__ = {
        "version_id_col": version
    }
