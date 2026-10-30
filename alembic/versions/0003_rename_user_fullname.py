"""rename user.name to fullname to match the sign-up field

Revision ID: 0003
Revises: 0002
Create Date: 2026-10-30

"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("user", "name", new_column_name="fullname")


def downgrade() -> None:
    op.alter_column("user", "fullname", new_column_name="name")
