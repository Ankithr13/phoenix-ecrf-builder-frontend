"""extraction jobs

Revision ID: 0002
Revises: 0001
Create Date: 2026-10-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table("extraction_job",
    sa.Column("id", sa.Integer(), nullable=False),
    sa.Column("protocol_id", sa.Integer(), nullable=False),
    sa.Column("status", sa.String(length=20), nullable=False),
    sa.Column("backend", sa.String(length=50), nullable=True),
    sa.Column("requested_by", sa.String(length=100), nullable=False),
    sa.Column("attempts", sa.Integer(), nullable=False),
    sa.Column("worker_id", sa.String(length=100), nullable=True),
    sa.Column("error", sa.Text(), nullable=True),
    sa.Column("result_version", sa.Integer(), nullable=True),
    sa.Column("created_at", sa.DateTime(), nullable=False),
    sa.Column("started_at", sa.DateTime(), nullable=True),
    sa.Column("finished_at", sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(["protocol_id"], ["protocol.id"], ),
    sa.PrimaryKeyConstraint("id")
    )
    op.create_index(op.f("ix_extraction_job_protocol_id"), "extraction_job", ["protocol_id"], unique=False)
    op.create_index(op.f("ix_extraction_job_status"), "extraction_job", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_extraction_job_status"), table_name="extraction_job")
    op.drop_index(op.f("ix_extraction_job_protocol_id"), table_name="extraction_job")
    op.drop_table("extraction_job")
