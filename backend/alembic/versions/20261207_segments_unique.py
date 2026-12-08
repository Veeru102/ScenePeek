"""segments: unique (chunk_id, index)

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-07

Guards against duplicate segments from two concurrent index_chunk writes for one chunk (a stalled,
reaped worker racing its replacement). Job fencing prevents that race; this makes it impossible.
Refuses to run if duplicates already exist rather than silently deleting rows.
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0007"
down_revision: Union[str, None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    dupes = op.get_bind().exec_driver_sql(
        "SELECT count(*) FROM (SELECT 1 FROM segments GROUP BY chunk_id, index HAVING count(*) > 1) d"
    ).scalar()
    if dupes:
        raise RuntimeError(f"{dupes} duplicated (chunk_id, index) groups in segments; reindex those chunks first")
    op.create_unique_constraint("uq_segments_chunk_index", "segments", ["chunk_id", "index"])


def downgrade() -> None:
    op.drop_constraint("uq_segments_chunk_index", "segments", type_="unique")
