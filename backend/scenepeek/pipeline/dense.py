"""Per-second SigLIP embeddings (dense_frames): sampling, writing and backfill.

The same SigLIP image tower as the keyframes, at 1 fps over the web transcode. Index time adds one
ffmpeg pass per chunk and ~14 ms of SigLIP per second of video on MPS (2.1 s per 150 s clip)."""

import uuid
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from scenepeek.core import storage
from scenepeek.core.logging import get_logger
from scenepeek.ml import siglip, versions
from scenepeek.models import DenseFrame, Video, VideoChunk
from scenepeek.models.chunk import ChunkStatus
from scenepeek.pipeline import media

FPS = 1.0
WIDTH = 480
log = get_logger(__name__)


def embed_span(video_id: str, idx: int, start: float, end: float) -> tuple[list[float], np.ndarray]:
    """(t_s, embeddings) for every second in [start, end) of the video."""
    src = media.cached(video_id, storage.web_key(video_id), "web.mp4")
    with TemporaryDirectory(prefix="dense-", dir=media.workdir(video_id, f"chunk_{idx}")) as scratch:
        paths = media.sample_frames(src, Path(scratch), start, end, FPS, WIDTH)
        with ExitStack() as stack:
            images = [stack.enter_context(Image.open(path)) for path in paths]
            vecs = siglip.embed_images(images)
    ts = [round(start + i / FPS, 3) for i in range(len(vecs))]
    keep = [i for i, t in enumerate(ts) if t < end]  # ffmpeg can emit a frame on the boundary
    return [ts[i] for i in keep], np.asarray(vecs)[keep]


def write(s: Session, video_id, chunk_id, ts: list[float], vecs: np.ndarray, model: str) -> None:
    """Replace a chunk's dense rows (idempotent; call inside the chunk's write transaction)."""
    s.execute(delete(DenseFrame).where(DenseFrame.chunk_id == chunk_id))
    if ts:
        s.execute(
            insert(DenseFrame),
            [
                {
                    "video_id": video_id,
                    "chunk_id": chunk_id,
                    "t_s": t,
                    "embedding": v.tolist(),
                    "model": model,
                }
                for t, v in zip(ts, vecs, strict=True)
            ],
        )


def backfill(s: Session, video_ids: list[uuid.UUID], force: bool = False) -> dict[str, int]:
    """Embed every done chunk of these videos that has no dense rows yet. Runs in-process (no job),
    one transaction per chunk, holding the chunk row lock so it cannot interleave with index_chunk."""
    model = versions.model_keys()["frame"]
    n = {"chunks": 0, "seconds": 0, "skipped": 0}
    for vid in video_ids:
        if s.get(Video, vid) is None:
            continue
        chunks = s.scalars(
            select(VideoChunk)
            .where(VideoChunk.video_id == vid, VideoChunk.status == ChunkStatus.DONE)
            .order_by(VideoChunk.index)
        ).all()
        for c in chunks:
            have = s.scalar(select(DenseFrame.t_s).where(DenseFrame.chunk_id == c.id).limit(1))
            if have is not None and not force:
                n["skipped"] += 1
                continue
            ts, vecs = embed_span(str(vid), c.index, c.start_s, c.end_s)
            s.execute(select(VideoChunk.id).where(VideoChunk.id == c.id).with_for_update())
            write(s, vid, c.id, ts, vecs, model)
            s.commit()
            n["chunks"] += 1
            n["seconds"] += len(ts)
        if chunks:
            media.drop_cache(str(vid))
    return n
