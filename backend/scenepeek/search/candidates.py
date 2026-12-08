"""Per-modality candidate retrieval against Postgres (pgvector + FTS + trigram)."""

import uuid
from dataclasses import dataclass

import numpy as np
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from scenepeek.core.config import get_settings


@dataclass
class Cand:
    segment_id: uuid.UUID
    score: float
    span: tuple[float, float] | None = None  # the best-matching window inside the segment, if known


def _vec(v: np.ndarray) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in v.tolist()) + "]"


def _filter(video_ids: list[uuid.UUID] | None, alias: str) -> str:
    return f" AND {alias}.video_id = ANY(:vids)" if video_ids else ""


EF_SEARCH_MAX = 1000  # pgvector's upper bound for hnsw.ef_search


async def _ann_budget(s: AsyncSession, rows: int) -> None:
    """Let an HNSW scan actually return `rows` rows.

    pgvector's HNSW index yields at most `hnsw.ef_search` tuples per scan (default 40) whatever the
    LIMIT says, and a WHERE filter (`video_id = ANY(...)`) is applied after the scan, so without this
    a lane asked for 200 candidates returned <= 40 (fewer when filtered). Iterative scans (pgvector
    >= 0.8) keep walking the graph until the LIMIT is met; strict_order keeps exact distance order.
    SET LOCAL scopes both to this lane's transaction (each lane runs in its own session)."""
    ef = min(EF_SEARCH_MAX, max(40, int(rows)))
    await s.execute(text(f"SET LOCAL hnsw.ef_search = {ef}"))
    await s.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))


async def by_text_vector(s: AsyncSession, q: np.ndarray, k: int, video_ids=None) -> list[Cand]:
    sql = text(
        f"""
        SELECT s.id, 1 - (s.text_embedding <=> CAST(:q AS vector)) AS score
        FROM segments s
        WHERE s.text_embedding IS NOT NULL {_filter(video_ids, "s")}
        ORDER BY s.text_embedding <=> CAST(:q AS vector)
        LIMIT :k
        """
    )
    await _ann_budget(s, k)
    rows = await s.execute(sql, {"q": _vec(q), "k": k, "vids": video_ids})
    return [Cand(r[0], float(r[1])) for r in rows]


async def by_caption(s: AsyncSession, q: np.ndarray, k: int, video_ids=None) -> list[Cand]:
    """Keyframe captions embedded with the text model: natural-language access to silent scenes."""
    sql = text(
        f"""
        SELECT s.id, 1 - (s.caption_embedding <=> CAST(:q AS vector)) AS score
        FROM segments s
        WHERE s.caption_embedding IS NOT NULL {_filter(video_ids, "s")}
        ORDER BY s.caption_embedding <=> CAST(:q AS vector)
        LIMIT :k
        """
    )
    await _ann_budget(s, k)
    rows = await s.execute(sql, {"q": _vec(q), "k": k, "vids": video_ids})
    return [Cand(r[0], float(r[1])) for r in rows]


async def by_visual_vector(s: AsyncSession, q: np.ndarray, k: int, video_ids=None) -> list[Cand]:
    """Nearest frames, max-pooled to their segment."""
    sql = text(
        f"""
        SELECT f.segment_id, MAX(1 - (f.visual_embedding <=> CAST(:q AS vector))) AS score
        FROM (
            SELECT segment_id, visual_embedding FROM frames
            WHERE visual_embedding IS NOT NULL {_filter(video_ids, "frames")}
            ORDER BY visual_embedding <=> CAST(:q AS vector)
            LIMIT :kf
        ) f
        GROUP BY f.segment_id
        ORDER BY score DESC
        LIMIT :k
        """
    )
    await _ann_budget(s, k * 3)
    rows = await s.execute(sql, {"q": _vec(q), "k": k, "kf": k * 3, "vids": video_ids})
    return [Cand(r[0], float(r[1])) for r in rows]


async def by_dense(s: AsyncSession, q: np.ndarray, k: int, video_ids=None) -> list[Cand]:
    """Exhaustive retrieval: nearest seconds over every per-second embedding, max-pooled to the
    segment containing them. Without an ANN index this is an exact scan of dense_frames."""
    sql = text(
        f"""
        WITH top AS (
            SELECT video_id, t_s, 1 - (embedding <=> CAST(:q AS halfvec)) AS score FROM dense_frames
            WHERE TRUE {_filter(video_ids, "dense_frames")}
            ORDER BY embedding <=> CAST(:q AS halfvec)
            LIMIT :kf
        )
        SELECT s.id, MAX(top.score) AS score
        FROM top JOIN segments s
          ON s.video_id = top.video_id AND top.t_s >= s.start_s AND top.t_s < s.end_s
        GROUP BY s.id
        ORDER BY score DESC
        LIMIT :k
        """
    )
    await _ann_budget(s, k * 3)
    rows = await s.execute(sql, {"q": _vec(q), "k": k, "kf": k * 3, "vids": video_ids})
    return [Cand(r[0], float(r[1])) for r in rows]


def _websearch(terms: list[str], phrases: list[str]) -> str:
    parts = [f'"{p}"' for p in phrases] + terms
    return " OR ".join(parts)


async def by_lexical(
    s: AsyncSession, terms: list[str], phrases: list[str], k: int, video_ids=None
) -> list[Cand]:
    if not terms and not phrases:
        return []
    sql = text(
        f"""
        SELECT s.id, ts_rank_cd(s.text_tsv, q, 32) AS score
        FROM segments s, websearch_to_tsquery('english', :q) q
        WHERE s.text_tsv @@ q {_filter(video_ids, "s")}
        ORDER BY score DESC
        LIMIT :k
        """
    )
    rows = await s.execute(sql, {"q": _websearch(terms, phrases), "k": k, "vids": video_ids})
    return [Cand(r[0], float(r[1])) for r in rows]


async def by_ocr(
    s: AsyncSession,
    ocr_q: str,
    terms: list[str],
    phrases: list[str],
    k: int,
    video_ids=None,
    trgm_threshold: float | None = None,
) -> list[Cand]:
    """FTS on the 'simple' config plus trigram word-similarity so noisy OCR still matches.

    The trigram test is the `<%` operator (word_similarity >= pg_trgm.word_similarity_threshold),
    not `word_similarity(...) > t`: only the operator can use the GIN trigram index, the function
    call forced a scan of every segment with OCR text."""
    if not ocr_q.strip():
        return []
    trgm = get_settings().ocr_trgm_threshold if trgm_threshold is None else trgm_threshold
    await s.execute(
        text("SELECT set_config('pg_trgm.word_similarity_threshold', :t, true)"), {"t": str(float(trgm))}
    )
    sql = text(
        f"""
        SELECT s.id,
               GREATEST(ts_rank_cd(s.ocr_tsv, q, 32), word_similarity(:raw, s.ocr_text)) AS score
        FROM segments s, websearch_to_tsquery('simple', :q) q
        WHERE s.ocr_text <> '' AND (s.ocr_tsv @@ q OR :raw <% s.ocr_text)
              {_filter(video_ids, "s")}
        ORDER BY score DESC
        LIMIT :k
        """
    )
    rows = await s.execute(
        sql,
        {"q": _websearch(terms, phrases) or ocr_q, "raw": ocr_q.lower(), "k": k, "vids": video_ids},
    )
    return [Cand(r[0], float(r[1])) for r in rows]


async def by_temporal(s: AsyncSession, q: np.ndarray, k: int, model_key: str, video_ids=None) -> list[Cand]:
    """Nearest multi-frame windows for this encoder version, max-pooled to their segment. The cast
    matches the partial expression index so the planner can use it."""
    dim = int(q.shape[0])
    sql = text(
        f"""
        SELECT w.segment_id, MAX(w.score) AS score,
               (ARRAY_AGG(w.start_s ORDER BY w.score DESC))[1] AS start_s,
               (ARRAY_AGG(w.end_s ORDER BY w.score DESC))[1] AS end_s
        FROM (
            SELECT segment_id, start_s, end_s,
                   1 - (embedding::vector({dim}) <=> CAST(:q AS vector({dim}))) AS score
            FROM embeddings
            WHERE kind = 'temporal' AND model_key = :model AND segment_id IS NOT NULL
                  {_filter(video_ids, "embeddings")}
            ORDER BY embedding::vector({dim}) <=> CAST(:q AS vector({dim}))
            LIMIT :kw
        ) w
        GROUP BY w.segment_id
        ORDER BY score DESC
        LIMIT :k
        """
    )
    await _ann_budget(s, k * 3)
    rows = await s.execute(sql, {"q": _vec(q), "k": k, "kw": k * 3, "model": model_key, "vids": video_ids})
    return [Cand(r[0], float(r[1]), (float(r[2]), float(r[3]))) for r in rows]
