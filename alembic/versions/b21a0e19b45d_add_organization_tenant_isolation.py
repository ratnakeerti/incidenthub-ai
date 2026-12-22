"""add organization tenant isolation

Revision ID: b21a0e19b45d
Revises: 3590a4fba999
Create Date: 2026-12-22 14:59:43.028835

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b21a0e19b45d'
down_revision: Union[str, Sequence[str], None] = '3590a4fba999'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade():

    op.create_table(
        "organizations",
        sa.Column(
            "id",
            sa.BigInteger(),
            autoincrement=True,
            nullable=False
        ),
        sa.Column(
            "name",
            sa.String(150),
            nullable=False
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default="1",
            nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name")
    )

    op.execute(
        "INSERT INTO organizations (id, name) "
        "VALUES (1, 'Default Organization')"
    )

    for table in ("users", "incidents"):

        op.add_column(
            table,
            sa.Column(
                "organization_id",
                sa.BigInteger(),
                nullable=True
            )
        )

        op.execute(
            f"UPDATE {table} "
            "SET organization_id = 1 "
            "WHERE organization_id IS NULL"
        )

        op.alter_column(
            table,
            "organization_id",
            existing_type=sa.BigInteger(),
            nullable=False
        )

        op.create_foreign_key(
            f"fk_{table}_organization",
            table,
            "organizations",
            ["organization_id"],
            ["id"]
        )

    op.create_index(
        "ix_users_organization_id",
        "users",
        ["organization_id"]
    )

    op.create_index(
        "idx_incidents_org_created",
        "incidents",
        ["organization_id", "created_at"]
    )

    op.create_index(
        "idx_incidents_org_status_severity_created",
        "incidents",
        [
            "organization_id",
            "status",
            "severity",
            "created_at"
        ]
    )


def downgrade():

    op.drop_index(
        "idx_incidents_org_status_severity_created",
        table_name="incidents"
    )

    op.drop_index(
        "idx_incidents_org_created",
        table_name="incidents"
    )

    op.drop_index(
        "ix_users_organization_id",
        table_name="users"
    )

    for table in ("users", "incidents"):

        op.drop_constraint(
            f"fk_{table}_organization",
            table,
            type_="foreignkey"
        )

        op.drop_column(
            table,
            "organization_id"
        )

    op.drop_table("organizations")

