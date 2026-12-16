"""index_chunk (ml queue): transcribe, segment, embed, OCR, and commit the chunk atomically."""

import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image
from sqlalchemy import delete, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from scenepeek.core import storage
from scenepeek.core.config import get_settings
from scenepeek.core.logging import get_logger
from scenepeek.core.metrics import INDEXED_VIDEO_SECONDS, TIME_TO_FIRST_SEARCHABLE, VIDEO_INDEX_WALL
from scenepeek.jobs import queue as q
from scenepeek.jobs.registry import JobContext
from scenepeek.ml import captioner, siglip, text_embed, versions, whisper
from scenepeek.ml import ocr as ocr_mod
from scenepeek.ml.whisper import UtteranceOut, Word
from scenepeek.models import DatasetVideo, Frame, Segment, Utterance, Video, VideoChunk
from scenepeek.models.chunk import ChunkStatus
from scenepeek.models.dataset import DatasetVideoStatus
from scenepeek.models.video import VideoStatus
from scenepeek.pipeline import dense, media
from scenepeek.pipeline.extract import manifest_key
from scenepeek.pipeline.frames import FrameRef, load_manifest, pick_distinct
from scenepeek.pipeline.segment import plan_segments

log = get_logger("index")
AUDIO_PAD_S = 1.0


def index_chunk(ctx: JobContext, payload: dict) -> None:
    settings = get_settings()
    video_id, idx = payload["video_id"], int(payload["chunk_index"])
    with ctx.session() as s:
        ctx.fence(s)
        chunk = s.scalar(select(VideoChunk).where(VideoChunk.video_id == video_id, VideoChunk.index == idx))
        if chunk is None:
            raise q.NonRetryableError(f"chunk {idx} missing")
        if chunk.status == ChunkStatus.DONE:
            return
        if chunk.extracted_at is None:
            raise RuntimeError("chunk not extracted yet")
        chunk.status, chunk.stage = ChunkStatus.RUNNING, "transcribe"
        s.commit()
        start, end, chunk_id = chunk.start_s, chunk.end_s, chunk.id

    try:
        _index(ctx, video_id, idx, chunk_id, start, end, settings)
    except q.LeaseLost:
        raise  # another attempt owns the chunk now: leave its state alone
    except Exception as e:
        record_chunk_error(ctx, chunk_id, e)
        raise


def _set_stage(ctx: JobContext, chunk_id, stage: str) -> None:
    ctx.check_lease()
    with ctx.session() as s:
        ctx.fence(s)
        s.get(VideoChunk, chunk_id).stage = stage
        s.commit()


def transcript_key(video_id: str, chunk_index: int) -> str:
    return f"videos/{video_id}/chunks/{chunk_index}/utterances.json"


def _transcribe_chunk(ctx, video_id: str, idx: int, chunk_id, start: float, end: float) -> list[UtteranceOut]:
    """Whisper is the expensive stage, so its output is checkpointed to storage: a retry after a
    crash in embedding/OCR/write reuses the transcript instead of re-running ASR."""
    with ctx.session() as s:
        checkpoint_key = s.get(VideoChunk, chunk_id).transcript_checkpoint_key
    key = checkpoint_key or transcript_key(video_id, idx)
    model = get_settings().whisper_model
    exists, _ = storage.object_exists(key)
    if exists:
        raw = json.loads(
            storage.internal_client().get_object(Bucket=storage.bucket(), Key=key)["Body"].read()
        )
        if raw.get("model") == model:  # a checkpoint from a different ASR model must not be reused
            utterances = [
                UtteranceOut(
                    u["start"], u["end"], u["text"], [Word(w["w"], w["s"], w["e"]) for w in u["words"]]
                )
                for u in raw["utterances"]
            ]
            ctx.log.info("transcript reused from checkpoint", utterances=len(utterances))
            return utterances

    audio = media.cached(video_id, storage.audio_key(video_id), "audio.wav")
    slice_start = max(0.0, start - AUDIO_PAD_S)
    with TemporaryDirectory(prefix="asr-", dir=media.workdir(video_id, f"chunk_{idx}")) as scratch:
        slice_path = Path(scratch) / "audio.wav"
        media.slice_audio(audio, slice_path, slice_start, end + AUDIO_PAD_S)
        utterances = whisper.transcribe(slice_path, offset_s=slice_start)
    for u in utterances:
        u.words = [w for w in u.words if start <= w.s < end]
    utterances = [u for u in utterances if u.words]
    for u in utterances:
        u.start, u.end = u.words[0].s, max(u.words[-1].e, u.words[0].s + 0.2)
        u.text = " ".join(w.w for w in u.words)
    payload = [
        {
            "start": u.start,
            "end": u.end,
            "text": u.text,
            "words": [{"w": w.w, "s": w.s, "e": w.e} for w in u.words],
        }
        for u in utterances
    ]
    checkpoint = json.dumps({"model": model, "utterances": payload}).encode()
    # Upload outside the database transaction. Only the owner can publish the pointer.
    # A stale worker can leave an unreferenced object but cannot overwrite a newer attempt.
    attempt_key = f"videos/{video_id}/chunks/{idx}/transcripts/{ctx.job['id']}-{ctx.job['attempts']}.json"
    ctx.check_lease()
    storage.upload_bytes(checkpoint, attempt_key, "application/json")
    with ctx.session() as s:
        ctx.fence(s)
        s.get(VideoChunk, chunk_id).transcript_checkpoint_key = attempt_key
        s.commit()
    ctx.log.info("transcribed", utterances=len(utterances), words=sum(len(u.words) for u in utterances))
    return utterances


def _index(ctx, video_id: str, idx: int, chunk_id, start: float, end: float, settings) -> None:
    # 1. transcribe (or reuse the checkpointed transcript)
    utterances = _transcribe_chunk(ctx, video_id, idx, chunk_id, start, end)
    with ctx.session() as s:
        ctx.fence(s)
        s.get(VideoChunk, chunk_id).transcribed_at = datetime.now(UTC)
        s.commit()

    # 2. segments
    _set_stage(ctx, chunk_id, "segment")
    drafts = plan_segments(
        start,
        end,
        utterances,
        target_s=settings.segment_target_s,
        min_s=settings.segment_min_s,
        max_s=settings.segment_max_s,
    )
    manifest = load_manifest(
        storage.internal_client()
        .get_object(Bucket=storage.bucket(), Key=manifest_key(video_id, idx))["Body"]
        .read()
    )
    seg_frames: list[list[FrameRef]] = []
    for d in drafts:
        inside = [f for f in manifest if d.start_s <= f.t_s < d.end_s]
        if not inside and manifest:
            inside = [min(manifest, key=lambda f: abs(f.t_s - (d.start_s + d.end_s) / 2))]
        seg_frames.append(pick_distinct(inside, settings.keyframes_per_segment))

    # 3. embeddings (batched across the whole chunk)
    _set_stage(ctx, chunk_id, "embed")
    texts = [d.context_text for d in drafts]
    text_vecs = text_embed.embed_passages([t if t else " " for t in texts])
    flat = [(si, f) for si, fs in enumerate(seg_frames) for f in fs]
    images, paths = [], []
    for _, f in flat:
        p = _frame_path(video_id, idx, f)
        paths.append(p)
        images.append(Image.open(p).convert("RGB"))
    vis_vecs = siglip.embed_images(images) if images else []

    # 3a. dense per-second embeddings for localisation
    dense_ts, dense_vecs = [], None
    if settings.dense_frames_enabled:
        _set_stage(ctx, chunk_id, "dense")
        dense_ts, dense_vecs = dense.embed_span(video_id, idx, start, end)

    # 3b. captions: one per distinct keyframe, merged per segment, embedded with bge
    frame_caps: list[str] = [""] * len(flat)
    caption_texts = [""] * len(drafts)
    cap_vecs = None
    if settings.captions_enabled and flat:
        _set_stage(ctx, chunk_id, "caption")
        uniq: dict[str, int] = {}  # phash -> position of the first image with that hash
        todo = []
        for k, (_, f) in enumerate(flat):
            if f.phash not in uniq:
                uniq[f.phash] = len(todo)
                todo.append(images[k])
        caps = captioner.caption_images(todo)
        for k, (_, f) in enumerate(flat):
            frame_caps[k] = caps[uniq[f.phash]]
        for si in range(len(drafts)):
            caption_texts[si] = captioner.merge_captions(
                [frame_caps[k] for k, (sj, _) in enumerate(flat) if sj == si]
            )
        if any(caption_texts):
            cap_vecs = text_embed.embed_passages([t if t else " " for t in caption_texts])
    for im in images:
        im.close()

    # 4. OCR
    frame_ocr: list[str] = [""] * len(flat)
    frame_boxes: list[list | None] = [None] * len(flat)
    if settings.ocr_enabled and flat:
        _set_stage(ctx, chunk_id, "ocr")
        seen: dict[str, tuple[str, list]] = {}
        for k, ((_, f), p) in enumerate(zip(flat, paths, strict=True)):
            if f.phash in seen:  # identical slide sampled twice
                frame_ocr[k], frame_boxes[k] = seen[f.phash]
                continue
            lines = ocr_mod.ocr_image(str(p))
            frame_ocr[k] = ocr_mod.lines_to_text(lines)
            frame_boxes[k] = [{"t": ln.text, "c": round(ln.conf, 3), "b": ln.box} for ln in lines] or None
            seen[f.phash] = (frame_ocr[k], frame_boxes[k])

    # 5. atomic write
    _set_stage(ctx, chunk_id, "write")
    keys = versions.model_keys()
    with ctx.session() as s:
        # Fenced: the lease check and the writes commit atomically, so a worker that stalled past its
        # lease (and was reaped while another attempt took over) cannot replace that attempt's rows.
        ctx.fence(s)
        s.execute(select(VideoChunk.id).where(VideoChunk.id == chunk_id).with_for_update())
        versions.register(s, keys)
        s.execute(delete(Segment).where(Segment.chunk_id == chunk_id))
        s.execute(delete(Utterance).where(Utterance.chunk_id == chunk_id))
        if dense_vecs is not None:
            dense.write(s, video_id, chunk_id, dense_ts, dense_vecs, keys["frame"])
        for u in utterances:
            s.add(
                Utterance(
                    video_id=video_id,
                    chunk_id=chunk_id,
                    start_s=u.start,
                    end_s=u.end,
                    text=u.text,
                    words=[{"w": w.w, "s": round(w.s, 2), "e": round(w.e, 2)} for w in u.words],
                )
            )
        seg_rows: list[Segment] = []
        for si, d in enumerate(drafts):
            ocr_text = _merge_ocr([frame_ocr[k] for k, (sj, _) in enumerate(flat) if sj == si])
            has_text = bool(d.context_text.strip())
            seg = Segment(
                video_id=video_id,
                chunk_id=chunk_id,
                index=idx * 10_000 + d.index,
                start_s=d.start_s,
                end_s=d.end_s,
                text=d.text,
                context_text=d.context_text,
                ocr_text=ocr_text,
                text_embedding=text_vecs[si].tolist() if has_text else None,
                embedding_model=keys["text"] if has_text else None,
                ocr_model=keys["ocr"] if settings.ocr_enabled else None,
                caption_text=caption_texts[si],
                caption_embedding=cap_vecs[si].tolist()
                if (cap_vecs is not None and caption_texts[si])
                else None,
                keyframe_key=seg_frames[si][0].key if seg_frames[si] else None,
            )
            s.add(seg)
            seg_rows.append(seg)
        s.flush()
        for k, (si, f) in enumerate(flat):
            s.add(
                Frame(
                    video_id=video_id,
                    segment_id=seg_rows[si].id,
                    t_s=f.t_s,
                    image_key=f.key,
                    visual_embedding=vis_vecs[k].tolist(),
                    visual_model=keys["frame"],
                    ocr_text=frame_ocr[k],
                    caption=frame_caps[k],
                    ocr_boxes=frame_boxes[k],
                    phash=f.phash,
                )
            )
        now = datetime.now(UTC)
        c = s.get(VideoChunk, chunk_id)
        c.status, c.stage, c.error, c.done_at = ChunkStatus.DONE, None, None, now
        c.embedded_at = now
        c.asr_model = keys["asr"]
        c.ocr_at = now if settings.ocr_enabled else None
        c.captioned_at = now if settings.captions_enabled else None
        video = s.get(Video, video_id)
        if video.first_searchable_at is None:
            video.first_searchable_at = now
            if video.upload_completed_at:
                TIME_TO_FIRST_SEARCHABLE.observe((now - video.upload_completed_at).total_seconds())
        INDEXED_VIDEO_SECONDS.inc(end - start)
        if settings.temporal_enabled:
            from scenepeek.pipeline.temporal import enqueue_for_chunk

            enqueue_for_chunk(s.connection(), video_id, idx, video.priority_band)
        s.commit()
        # separate transaction: it must see chunks other workers committed concurrently
        finalize_and_release(s, video)
    ctx.log.info("chunk indexed", segments=len(drafts), frames=len(flat))


def _frame_path(video_id: str, idx: int, f: FrameRef) -> Path:
    """Reuse the local sample if this worker extracted the chunk; otherwise fetch from storage."""
    local = media.workdir(video_id, f"chunk_{idx}", "keyframes") / f"{f.t_ms}.jpg"
    if not local.exists():
        storage.download_file(f.key, local)
    return local


def _merge_ocr(texts: list[str]) -> str:
    seen: set[str] = set()
    out: list[str] = []
    for t in texts:
        for line in t.splitlines():
            key = line.strip().lower()
            if key and key not in seen:
                seen.add(key)
                out.append(line.strip())
    return "\n".join(out)


def finalize_and_release(s: Session, video: Video) -> None:
    """Finalize, and once the video is terminal drop this host's scratch for it (decoded audio,
    transcode, chunk work dirs: ~25 MB per 150 s clip, GBs per hour of video). Everything later
    stages need is in object storage and is re-downloaded on demand."""
    done = finalize_if_complete(s, video)
    s.commit()
    if done and not get_settings().keep_media_cache and not get_settings().temporal_enabled:
        media.drop_cache(str(video.id))


def finalize_if_complete(s: Session, video: Video) -> bool:
    """Once every chunk is terminal, flip the video to ready/failed and queue the timeline.

    Two workers finishing the last two chunks both get here; the video row lock serialises them and
    the refreshed status makes the second a no-op (it used to enqueue a second timeline job)."""
    video = s.execute(
        select(Video).where(Video.id == video.id).with_for_update().execution_options(populate_existing=True)
    ).scalar_one()
    counts = dict(
        s.execute(
            select(VideoChunk.status, func.count())
            .where(VideoChunk.video_id == video.id)
            .group_by(VideoChunk.status)
        ).all()
    )
    total = sum(counts.values())
    terminal = counts.get(ChunkStatus.DONE, 0) + counts.get(ChunkStatus.FAILED, 0)
    if total == 0 or terminal < total or video.status in (VideoStatus.READY, VideoStatus.FAILED):
        return False
    now = datetime.now(UTC)
    video.completed_at = now
    if counts.get(ChunkStatus.FAILED, 0):
        video.status = VideoStatus.FAILED
        video.error = f"{counts[ChunkStatus.FAILED]} of {total} chunks failed"
    else:
        video.status = VideoStatus.READY
        video.error = None
        if video.upload_completed_at:
            VIDEO_INDEX_WALL.observe((now - video.upload_completed_at).total_seconds())
        if video.source != "upload":
            for dv in s.scalars(select(DatasetVideo).where(DatasetVideo.video_id == video.id)):
                dv.status = DatasetVideoStatus.INDEXED
    if counts.get(ChunkStatus.DONE, 0):
        q.enqueue_sync(
            s.connection(),
            "build_timeline",
            {"video_id": str(video.id)},
            idempotency_key=f"timeline:{video.id}:{now.isoformat()}",
            queue="ml",
            priority=video.priority_band + 5,
            video_id=video.id,
        )
    return True


def fail_chunk(s: Session, chunk: VideoChunk, error: str) -> None:
    """Terminal failure: mark the chunk FAILED and let the video finalize if nothing is left."""
    chunk.error = error[:2000]
    chunk.status = ChunkStatus.FAILED
    video = s.get(Video, chunk.video_id)
    s.commit()
    finalize_and_release(s, video)


def record_chunk_error(ctx: JobContext, chunk_id, e: Exception) -> None:
    """Persist the error on the chunk; mark it failed only when the job has no retries left."""
    job = ctx.job
    final = isinstance(e, q.NonRetryableError) or job["attempts"] >= job["max_attempts"]
    with ctx.session() as s:
        try:
            ctx.fence(s)
        except q.LeaseLost:
            return  # a newer attempt owns the chunk; its state is not ours to change
        c = s.get(VideoChunk, chunk_id)
        if final:
            fail_chunk(s, c, f"{type(e).__name__}: {e}")
            return
        c.error = f"{type(e).__name__}: {e}"[:2000]
        c.status = ChunkStatus.PENDING
        s.commit()


_CHUNK_JOB_TYPES = ("extract_chunk", "index_chunk")


def fail_dead_chunk_jobs(engine: Engine, reaped: list[dict]) -> None:
    """After the reaper kills a chunk job for good, fail its chunk so the video can finalize.

    Without this a video whose worker died on its last attempt stays `processing` forever.
    """
    for row in reaped:
        if row.get("status") != "dead" or row.get("type") not in _CHUNK_JOB_TYPES:
            continue
        payload = row.get("payload") or {}
        try:
            with Session(engine) as s:
                chunk = s.scalar(
                    select(VideoChunk).where(
                        VideoChunk.video_id == payload["video_id"],
                        VideoChunk.index == int(payload["chunk_index"]),
                    )
                )
                if chunk is None or chunk.status == ChunkStatus.DONE:
                    continue
                fail_chunk(s, chunk, row.get("last_error") or "job reaped as dead")
        except Exception:
            log.exception("failed to mark reaped chunk as failed", job=str(row.get("id")))
