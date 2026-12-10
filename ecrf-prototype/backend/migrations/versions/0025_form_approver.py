"""One named person approves or rejects fields on a protocol's form. The
client asked for a single approver, with decisions made in the CRF review
meeting; everyone else edits, flags and comments.

Revision ID: 0025
Revises: 0024
Create Date: 2026-12-04
"""
import sqlalchemy as sa
from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("protocol") as b:
        b.add_column(sa.Column("form_approver_id", sa.Integer, nullable=True))
        b.create_foreign_key("fk_protocol_form_approver", "user", ["form_approver_id"], ["id"])


def downgrade() -> None:
    with op.batch_alter_table("protocol") as b:
        b.drop_constraint("fk_protocol_form_approver", type_="foreignkey")
        b.drop_column("form_approver_id")
