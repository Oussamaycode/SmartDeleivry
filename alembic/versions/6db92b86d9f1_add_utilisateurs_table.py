"""add utilisateurs table

Revision ID: 6db92b86d9f1
Revises: 4a8b3d4b930e
Create Date: 2026-12-21 17:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "6db92b86d9f1"
down_revision: Union[str, Sequence[str], None] = "4a8b3d4b930e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "utilisateurs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "role",
            sa.Enum(
                "client_expediteur",
                "livreur",
                name="userrole",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sender_id", sa.Integer(), nullable=True),
        sa.Column("courier_id", sa.Integer(), nullable=True),
        sa.CheckConstraint(
            "(role = 'client_expediteur' AND sender_id IS NOT NULL "
            "AND courier_id IS NULL) OR "
            "(role = 'livreur' AND courier_id IS NOT NULL "
            "AND sender_id IS NULL)",
            name="ck_utilisateurs_role_profile",
        ),
        sa.ForeignKeyConstraint(
            ["courier_id"], ["couriers.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["sender_id"], ["senders.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("courier_id"),
        sa.UniqueConstraint("sender_id"),
    )
    with op.batch_alter_table("utilisateurs", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_utilisateurs_created_at"), ["created_at"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_utilisateurs_email"), ["email"], unique=True
        )
        batch_op.create_index(
            batch_op.f("ix_utilisateurs_role"), ["role"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("utilisateurs", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_utilisateurs_role"))
        batch_op.drop_index(batch_op.f("ix_utilisateurs_email"))
        batch_op.drop_index(batch_op.f("ix_utilisateurs_created_at"))

    op.drop_table("utilisateurs")
