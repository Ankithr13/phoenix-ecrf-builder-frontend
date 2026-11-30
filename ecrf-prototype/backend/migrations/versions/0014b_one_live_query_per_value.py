"""One live query per entered value from a person, in the database.

Revision ID: 0014b
Revises: 0014
Create Date: 2026-11-30

The route already refuses a second live query on a value, but it reads and
then writes, so two requests at once could both open one. A partial unique
index closes that gap. Queries raised by an edit check (raised_by 'system')
are left out: each check keeps its own query, and two checks can point at
the same value. Named 0014b so the parts stacked on this one keep their
numbers; the next migration revises this one.
"""
import sqlalchemy as sa
from alembic import op

revision = "0014b"
down_revision = "0014"
branch_labels = None
depends_on = None

LIVE = "observation_id IS NOT NULL AND status IN ('open', 'answered') AND raised_by <> 'system'"


def upgrade() -> None:
    op.create_index("uq_query_one_live_per_value", "query", ["observation_id"], unique=True,
                    sqlite_where=sa.text(LIVE), postgresql_where=sa.text(LIVE))


def downgrade() -> None:
    op.drop_index("uq_query_one_live_per_value", table_name="query")
