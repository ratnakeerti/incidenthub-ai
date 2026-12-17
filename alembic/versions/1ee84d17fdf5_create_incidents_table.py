"""create incidents table

Revision ID: 1ee84d17fdf5
Revises: 
Create Date: 2026-12-16 19:40:13.967334

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1ee84d17fdf5'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    op.create_table(
        "incidents",

        sa.Column(
            "id",
            sa.BigInteger(),
            autoincrement=True,
            nullable=False
        ),

        sa.Column(
            "title",
            sa.String(length=200),
            nullable=False
        ),

        sa.Column(
            "severity",
            sa.String(length=2),
            nullable=False
        ),

        sa.Column(
            "status",
            sa.String(length=20),
            server_default="OPEN",
            nullable=False
        ),

        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False
        ),

        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False
        ),

        sa.PrimaryKeyConstraint("id"),

        sa.CheckConstraint(
            "severity IN ('P1', 'P2', 'P3', 'P4')",
            name="chk_incident_severity"
        ),

        sa.CheckConstraint(
            "status IN ('OPEN', 'RESOLVED')",
            name="chk_incident_status"
        )
    )


def downgrade() -> None:

    op.drop_table("incidents")

