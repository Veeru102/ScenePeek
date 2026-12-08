"""baseline schema (frozen DDL equivalent to the original revisions 0001-0006)

Revision ID: 0001
Revises:
Create Date: 2026-09-13
"""

from pathlib import Path
from typing import Sequence, Union

from alembic import op
from scenepeek.core.config import get_settings

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BASELINE = Path(__file__).resolve().parent.parent / "baseline_0006.sql"
TABLES = (
    "training_examples", "experiment_results", "experiments", "dataset_queries", "dataset_videos",
    "datasets", "embeddings", "index_versions", "metric_samples", "jobs", "topics", "frames",
    "segments", "utterances", "video_chunks", "videos",
)


def upgrade() -> None:
    s = get_settings()
    bind = op.get_bind()
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    ddl = BASELINE.read_text().replace("{TEXT_DIM}", str(s.text_embed_dim))
    ddl = ddl.replace("{VISUAL_DIM}", str(s.visual_embed_dim))
    for stmt in ddl.split(";\n"):
        body = "\n".join(ln for ln in stmt.splitlines() if not ln.startswith("--")).strip()
        if body:
            bind.exec_driver_sql(body)
    op.execute(f"COMMENT ON TABLE segments IS 'text_embedding dim={s.text_embed_dim} model={s.text_embed_model}'")
    op.execute(
        f"COMMENT ON TABLE frames IS 'visual_embedding dim={s.visual_embed_dim} model={s.visual_embed_model}'"
    )


def downgrade() -> None:
    for t in TABLES:
        op.execute(f"DROP TABLE IF EXISTS {t} CASCADE")
