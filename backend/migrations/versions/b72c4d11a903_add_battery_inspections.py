"""add battery inspection records

Revision ID: b72c4d11a903
Revises: a51d8f3c9e20
Create Date: 2026-12-18
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b72c4d11a903"
down_revision: Union[str, Sequence[str], None] = "a51d8f3c9e20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "battery_inspections",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("battery_id", sa.Integer(), nullable=False),
        sa.Column("inspector_user_id", sa.Integer(), nullable=True),
        sa.Column("inspection_type", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("findings", sa.Text(), nullable=True),
        sa.Column("recommendations", sa.Text(), nullable=True),
        sa.Column("component_code", sa.String(length=60), nullable=True),
        sa.Column("component_location", sa.String(length=160), nullable=True),
        sa.Column("temperature_c", sa.Float(), nullable=True),
        sa.Column("voltage_v", sa.Float(), nullable=True),
        sa.Column("current_a", sa.Float(), nullable=True),
        sa.Column("data_source", sa.String(length=20), nullable=False),
        sa.Column("source_reference", sa.String(length=160), nullable=True),
        sa.Column("inspected_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["battery_id"], ["batteries.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["inspector_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_battery_inspections_battery_id", "battery_inspections", ["battery_id"], unique=False)
    op.create_index("ix_battery_inspections_inspector_user_id", "battery_inspections", ["inspector_user_id"], unique=False)
    op.create_index("ix_battery_inspections_inspected_at", "battery_inspections", ["inspected_at"], unique=False)
    op.create_index("ix_battery_inspections_battery_inspected", "battery_inspections", ["battery_id", "inspected_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_battery_inspections_battery_inspected", table_name="battery_inspections")
    op.drop_index("ix_battery_inspections_inspected_at", table_name="battery_inspections")
    op.drop_index("ix_battery_inspections_inspector_user_id", table_name="battery_inspections")
    op.drop_index("ix_battery_inspections_battery_id", table_name="battery_inspections")
    op.drop_table("battery_inspections")
