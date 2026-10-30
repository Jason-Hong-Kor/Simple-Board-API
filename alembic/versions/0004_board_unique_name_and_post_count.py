"""unique active board name and denormalized post count

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-30

"""

from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE UNIQUE INDEX uq_board_active_name ON board (name) WHERE deleted_at IS NULL"
    )
    op.add_column("board", sa.Column("post_count", sa.Integer(), nullable=False, server_default="0"))
    op.execute(
        "UPDATE board SET post_count = counted.total "
        "FROM (SELECT board_id, count(*) AS total FROM post WHERE deleted_at IS NULL GROUP BY board_id) AS counted "
        "WHERE board.id = counted.board_id"
    )
    op.execute(
        "CREATE INDEX ix_board_active_post_count ON board (post_count DESC, id DESC) WHERE deleted_at IS NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_board_active_post_count")
    op.drop_column("board", "post_count")
    op.execute("DROP INDEX IF EXISTS uq_board_active_name")
