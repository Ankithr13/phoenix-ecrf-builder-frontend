"""Extraction jobs say which kind of run they are. The Extract button runs
pass two on a visit list a person has confirmed; that now goes through the
job queue too, instead of running inside the web request.

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-10
"""
import sqlalchemy as sa
from alembic import op

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("extraction_job") as b:
        b.add_column(sa.Column("kind", sa.String(20), nullable=False, server_default="full"))


def downgrade() -> None:
    with op.batch_alter_table("extraction_job") as b:
        b.drop_column("kind")
