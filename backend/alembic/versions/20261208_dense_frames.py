"""dense_frames: one SigLIP embedding per second, for within-video localisation

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-08
"""

from typing import Sequence, Union

from alembic import op

from scenepeek.core.config import get_settings

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    dim = get_settings().visual_embed_dim
    op.get_bind().exec_driver_sql(
        f"""
        CREATE TABLE dense_frames (
            video_id uuid NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            t_s double precision NOT NULL,
            chunk_id uuid NOT NULL REFERENCES video_chunks(id) ON DELETE CASCADE,
            embedding halfvec({dim}) NOT NULL,
            model varchar(128) NOT NULL,
            PRIMARY KEY (video_id, t_s)
        )
        """
    )
    op.create_index("ix_dense_frames_chunk_id", "dense_frames", ["chunk_id"])


def downgrade() -> None:
    op.drop_table("dense_frames")
