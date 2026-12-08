import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import Float, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from scenepeek.core.db import Base
from scenepeek.models._common import created_at_col, uuid_pk


class Embedding(Base):
    """Versioned vector store: one row per (span, kind, model). The column is dimension-less so
    models of different widths coexist; each (kind, model) gets its own partial expression HNSW
    index (`embedding::vector(dim)`) built when the version is marked ready, so a new model can be
    backfilled and evaluated next to the old one before anything is retired."""

    __tablename__ = "embeddings"
    __table_args__ = (
        Index("ix_embeddings_kind_model_video", "kind", "model_key", "video_id"),
        Index("ix_embeddings_segment", "segment_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    video_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("videos.id", ondelete="CASCADE"), nullable=False
    )
    segment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("segments.id", ondelete="CASCADE")
    )
    chunk_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("video_chunks.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    model_key: Mapped[str] = mapped_column(String(128), nullable=False)
    start_s: Mapped[float] = mapped_column(Float, nullable=False)
    end_s: Mapped[float] = mapped_column(Float, nullable=False)
    embedding = mapped_column(Vector(), nullable=False)
    created_at: Mapped[datetime] = created_at_col()


def hnsw_index_name(kind: str, model_key: str) -> str:
    safe = "".join(c if c.isalnum() else "_" for c in model_key.lower())
    return f"ix_emb_{kind}_{safe}"[:63]


def hnsw_index_sql(kind: str, model_key: str, dim: int) -> str:
    name = hnsw_index_name(kind, model_key)
    return (
        f"CREATE INDEX IF NOT EXISTS {name} ON embeddings USING hnsw "
        f"((embedding::vector({dim})) vector_cosine_ops) "
        f"WHERE kind = '{kind}' AND model_key = '{model_key}'"
    )
