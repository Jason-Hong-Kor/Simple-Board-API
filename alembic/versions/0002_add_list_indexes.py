"""add partial indexes for active board and post lists

Revision ID: 0002
Revises: 0001
Create Date: 2026-10-30

"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX ix_board_active_created_at ON board (created_at DESC) WHERE deleted_at IS NULL"
    )
    op.execute(
        "CREATE INDEX ix_post_board_active_created_at "
        "ON post (board_id, created_at DESC) WHERE deleted_at IS NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_post_board_active_created_at")
    op.execute("DROP INDEX IF EXISTS ix_board_active_created_at")
