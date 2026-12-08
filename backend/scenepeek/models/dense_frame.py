import uuid

from pgvector.sqlalchemy import HALFVEC
from sqlalchemy import Float, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from scenepeek.core.config import get_settings
from scenepeek.core.db import Base

_VISUAL_DIM = get_settings().visual_embed_dim


class DenseFrame(Base):
    """One SigLIP embedding per second of video, for localising a moment inside a retrieved video.

    Keyframes (`frames`) are a few per segment and serve retrieval; these are every second and serve
    localisation: a query is scored against all of a candidate video's seconds and spans are grown
    from the similarity curve (search/localize.py). halfvec: half the storage, no measurable loss
    for a cosine curve. No ANN index by default: localisation scores a handful of videos exactly."""

    __tablename__ = "dense_frames"

    video_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("videos.id", ondelete="CASCADE"), primary_key=True
    )
    t_s: Mapped[float] = mapped_column(Float, primary_key=True)
    chunk_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("video_chunks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    embedding = mapped_column(HALFVEC(_VISUAL_DIM), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
