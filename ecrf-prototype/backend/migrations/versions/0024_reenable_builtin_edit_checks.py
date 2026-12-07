"""Re-enable previously disabled built-in edit checks.

Revision ID: 0024
Revises: 0023
Create Date: 2026-12-04
"""

import sqlalchemy as sa
from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    checks = sa.table("edit_check", sa.column("origin", sa.String), sa.column("enabled", sa.Boolean))
    op.execute(checks.update().where(checks.c.origin == "builtin", checks.c.enabled.is_(False)).values(enabled=True))


def downgrade() -> None:
    # The upgrade does not store which built-in checks were disabled.
    pass
