"""Publish attempt-scoped transcripts through fenced database state."""

import sqlalchemy as sa

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("video_chunks", sa.Column("transcript_checkpoint_key", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("video_chunks", "transcript_checkpoint_key")
