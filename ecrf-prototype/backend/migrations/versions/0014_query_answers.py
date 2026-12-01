"""Every answer to a query is kept.

Revision ID: 0014
Revises: 0013
Create Date: 2026-11-10

"Answer again" used to overwrite the previous answer, its author and its
time. Each answer is now a row of its own; the columns on the query keep
the latest one. Existing answers are copied across.
"""
import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "query_answer",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("query_id", sa.Integer, sa.ForeignKey("query.id"), nullable=False),
        sa.Column("text", sa.String(1000), nullable=False),
        sa.Column("new_value", sa.String(500), nullable=True),
        sa.Column("answered_by", sa.String(100), nullable=False),
        sa.Column("answered_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_query_answer_query_id", "query_answer", ["query_id"])
    op.get_bind().execute(sa.text("""
        INSERT INTO query_answer (query_id, text, answered_by, answered_at)
        SELECT id, answer_text, answered_by, answered_at FROM "query"
        WHERE answer_text IS NOT NULL AND answered_by IS NOT NULL AND answered_at IS NOT NULL"""))


def downgrade() -> None:
    op.drop_index("ix_query_answer_query_id", table_name="query_answer")
    op.drop_table("query_answer")
