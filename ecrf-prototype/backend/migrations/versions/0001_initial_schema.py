"""initial schema: protocol, ecrf_version, observation

Revision ID: 0001
Revises:
Create Date: 2026-10-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table("protocol",
    sa.Column("id", sa.Integer(), nullable=False),
    sa.Column("name", sa.String(length=200), nullable=False),
    sa.Column("filename", sa.String(length=300), nullable=False),
    sa.Column("text_hash", sa.String(length=64), nullable=False),
    sa.Column("normalised", sa.Text(), nullable=False),
    sa.Column("sections", sa.JSON(), nullable=False),
    sa.Column("pages", sa.Integer(), nullable=False),
    sa.Column("tokens_estimate", sa.Integer(), nullable=False),
    sa.Column("uploaded_by", sa.String(length=100), nullable=False),
    sa.Column("uploaded_at", sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint("id")
    )
    op.create_table("ecrf_version",
    sa.Column("id", sa.Integer(), nullable=False),
    sa.Column("protocol_id", sa.Integer(), nullable=False),
    sa.Column("protocol_hash", sa.String(length=64), nullable=False),
    sa.Column("version", sa.Integer(), nullable=False),
    sa.Column("content", sa.JSON(), nullable=False),
    sa.Column("created_by", sa.String(length=100), nullable=False),
    sa.Column("created_at", sa.DateTime(), nullable=False),
    sa.Column("note", sa.String(length=500), nullable=True),
    sa.ForeignKeyConstraint(["protocol_id"], ["protocol.id"], ),
    sa.PrimaryKeyConstraint("id"),
    sa.UniqueConstraint("protocol_id", "version")
    )
    op.create_table("observation",
    sa.Column("id", sa.Integer(), nullable=False),
    sa.Column("protocol_id", sa.Integer(), nullable=False),
    sa.Column("subject_id", sa.String(length=50), nullable=False),
    sa.Column("visit", sa.String(length=100), nullable=False),
    sa.Column("field_name", sa.String(length=200), nullable=False),
    sa.Column("repeat_num", sa.Integer(), nullable=False),
    sa.Column("value_num", sa.Float(), nullable=True),
    sa.Column("value_text", sa.String(length=500), nullable=True),
    sa.Column("synthetic", sa.Boolean(), nullable=False),
    sa.Column("entered_by", sa.String(length=100), nullable=False),
    sa.Column("entered_at", sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(["protocol_id"], ["protocol.id"], ),
    sa.PrimaryKeyConstraint("id"),
    sa.UniqueConstraint("protocol_id", "subject_id", "visit", "field_name", "repeat_num")
    )
    op.create_index("ix_protocol_text_hash", "protocol", ["text_hash"])
    op.create_index("ix_observation_protocol_id", "observation", ["protocol_id"])


def downgrade() -> None:
    op.drop_index("ix_observation_protocol_id", table_name="observation")
    op.drop_index("ix_protocol_text_hash", table_name="protocol")
    op.drop_table("observation")
    op.drop_table("ecrf_version")
    op.drop_table("protocol")
