"""Vector lanes must return the number of candidates they are asked for (pgvector HNSW cap)."""

import asyncio

import numpy as np
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import Session

from scenepeek.models import Frame, Segment, Video, VideoChunk
from scenepeek.search import candidates as cand

N_VIDEOS, SEGS_PER_VIDEO = 3, 100


def _seed(engine) -> list:
    rng = np.random.default_rng(0)
    vids = []
    with Session(engine) as s:
        for v_i in range(N_VIDEOS):
            v = Video(title=f"v{v_i}", original_key="k", status="ready")
            s.add(v)
            s.flush()
            c = VideoChunk(video_id=v.id, index=0, start_s=0, end_s=1000, status="done")
            s.add(c)
            s.flush()
            for i in range(SEGS_PER_VIDEO):
                sg = Segment(
                    video_id=v.id,
                    chunk_id=c.id,
                    index=i,
                    start_s=i * 10.0,
                    end_s=i * 10.0 + 10,
                    text_embedding=rng.standard_normal(384).astype(np.float32).tolist(),
                )
                s.add(sg)
                s.flush()
                for j in range(2):
                    s.add(
                        Frame(
                            video_id=v.id,
                            segment_id=sg.id,
                            t_s=i * 10.0 + j,
                            image_key="f",
                            visual_embedding=rng.standard_normal(768).astype(np.float32).tolist(),
                        )
                    )
            vids.append(v.id)
        s.commit()
    with engine.begin() as conn:
        conn.execute(text("ANALYZE segments"))
        conn.execute(text("ANALYZE frames"))
    return vids


def _run(test_db_url, fn):
    async def go():
        aeng = create_async_engine(test_db_url.replace("+psycopg", "+asyncpg"))
        try:
            async with AsyncSession(aeng) as s:
                # tiny tables would otherwise be seq-scanned (exact): force the HNSW path under test
                await s.execute(text("SET enable_seqscan = off"))
                return await fn(s)
        finally:
            await aeng.dispose()

    return asyncio.run(go())


def test_hnsw_default_caps_rows_at_ef_search(engine, test_db_url):
    """Documents the bug the lanes guard against: a plain HNSW scan stops at ef_search=40 rows."""
    _seed(engine)
    q = np.random.default_rng(1).standard_normal(384).astype(np.float32)

    async def raw(s):
        plan = "\n".join(
            r[0]
            for r in await s.execute(
                text(
                    "EXPLAIN SELECT id FROM segments ORDER BY text_embedding <=> CAST(:q AS vector) LIMIT 200"
                ),
                {"q": cand._vec(q)},
            )
        )
        rows = await s.execute(
            text("SELECT id FROM segments ORDER BY text_embedding <=> CAST(:q AS vector) LIMIT 200"),
            {"q": cand._vec(q)},
        )
        return plan, len(rows.all())

    plan, n = _run(test_db_url, raw)
    assert "ix_segments_text_embedding" in plan
    assert n == 40


def test_text_lane_returns_min_k_n_with_and_without_filter(engine, test_db_url):
    vids = _seed(engine)
    q = np.random.default_rng(1).standard_normal(384).astype(np.float32)

    async def lanes(s):
        unfiltered = await cand.by_text_vector(s, q, 200)
        one_video = await cand.by_text_vector(s, q, 200, [vids[0]])
        two_videos = await cand.by_text_vector(s, q, 150, vids[:2])
        return unfiltered, one_video, two_videos

    unfiltered, one_video, two_videos = _run(test_db_url, lanes)
    assert len(unfiltered) == 200
    assert len(one_video) == SEGS_PER_VIDEO  # every segment of the filtered video, not <= 40
    assert len(two_videos) == 150
    scores = [c.score for c in unfiltered]
    assert scores == sorted(scores, reverse=True)  # strict_order keeps exact distance order


def test_visual_lane_pools_enough_frames(engine, test_db_url):
    vids = _seed(engine)
    q = np.random.default_rng(2).standard_normal(768).astype(np.float32)

    async def lanes(s):
        return await cand.by_visual_vector(s, q, 100), await cand.by_visual_vector(s, q, 100, [vids[1]])

    unfiltered, filtered = _run(test_db_url, lanes)
    # 300 frames requested (3 per candidate segment) -> far more than 40 distinct segments
    assert len(unfiltered) == 100
    assert len(filtered) == SEGS_PER_VIDEO
    assert len({c.segment_id for c in unfiltered}) == 100


def test_ocr_lane_uses_trigram_index_and_matches_noisy_text(engine, test_db_url):
    vids = _seed(engine)
    with Session(engine) as s:
        segs = s.query(Segment).filter(Segment.video_id == vids[0]).order_by(Segment.index).limit(3).all()
        segs[0].ocr_text = "Gradiant Descnet on convex losses"  # noisy OCR of the target phrase
        segs[1].ocr_text = "gradient descent"
        segs[2].ocr_text = "unrelated slide title"
        s.commit()
        want = {segs[0].id, segs[1].id}

    async def lane(s):
        plan = "\n".join(
            r[0]
            for r in await s.execute(
                text("EXPLAIN SELECT id FROM segments s WHERE s.ocr_text <> '' AND :raw <% s.ocr_text"),
                {"raw": "gradient descent"},
            )
        )
        hits = await cand.by_ocr(s, "gradient descent", ["gradient", "descent"], [], 10, trgm_threshold=0.45)
        strict = await cand.by_ocr(
            s, "gradient descent", ["gradient", "descent"], [], 10, trgm_threshold=0.99
        )
        return plan, hits, strict

    plan, hits, strict = _run(test_db_url, lane)
    assert "ix_segments_ocr_trgm" in plan
    assert {c.segment_id for c in hits} == want  # the noisy line is found by similarity
    assert {c.segment_id for c in strict} == {segs[1].id}  # threshold is honoured (FTS still matches)
