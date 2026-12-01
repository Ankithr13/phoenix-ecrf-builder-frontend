"""An admin can delegate data entry to an investigator. Off for everyone until
an admin turns it on. An option for sites where the investigator also enters
data: Phoenix's roles document gives the Principal Investigator review and
sign-off, and data entry "when delegated/configured" to the Sub-Investigator.

Revision ID: 0023
Revises: 0022
Create Date: 2026-11-19
"""
import sqlalchemy as sa
from alembic import op

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("user") as b:
        b.add_column(sa.Column("data_entry_delegated", sa.Boolean, nullable=False, server_default=sa.false()))


def downgrade() -> None:
    with op.batch_alter_table("user") as b:
        b.drop_column("data_entry_delegated")
