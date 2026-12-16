"""Multi-stage search: plan -> encode -> candidates (parallel) -> fuse -> rerank -> dedup."""

import asyncio
import html
import re
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import numpy as np
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from scenepeek.core.db import get_sessionmaker
from scenepeek.core.metrics import SEARCH_LATENCY, record_sample
from scenepeek.models import Segment, Video
from scenepeek.search import candidates as cand
from scenepeek.search.config import SearchConfig
from scenepeek.search.dedup import Hit, suppress
from scenepeek.search.fusion import Fused, fuse
from scenepeek.search.planner import QueryPlan, plan


@dataclass
class SearchOptions:
    video_ids: list[uuid.UUID] | None = None
    limit: int = 20
    weights: dict[str, float] | None = None
    rerank: bool | None = None
    fusion: str | None = None
    candidates: int | None = None
    router: str | None = None
    debug: bool = False  # also return each lane's ranked list (used by the eval harness)
    include_visual_trace: bool = False
    config: SearchConfig | None = None  # full ranking configuration (experiments); settings otherwise

    def resolve(self) -> SearchConfig:
        cfg = self.config or SearchConfig.from_settings()
        over: dict = {}
        if self.rerank is not None:
            over["rerank"] = self.rerank
        if self.fusion:
            over["fusion"] = self.fusion
        if self.candidates:
            over["candidates"] = self.candidates
        if self.router:
            over["router"] = self.router
        return cfg.with_overrides(over)


@dataclass(frozen=True)
class Observation:
    kind: str
    start_s: float
    end_s: float
    sample_times_s: tuple[float, ...] = ()


@dataclass
class ResultHit:
    segment: Segment
    video: Video
    start_s: float
    end_s: float
    score: float
    signals: dict[str, float] = field(default_factory=dict)
    observation: Observation | None = None


@dataclass
class SearchResult:
    plan: QueryPlan
    hits: list[ResultHit]
    timings_ms: dict[str, float]
    total_candidates: int
    lanes: dict[str, list[Hit]] | None = None  # per-lane ranked candidates, only when debug=True
    config: SearchConfig | None = None
    visual_traces: dict[uuid.UUID, list[tuple[float, float]]] = field(default_factory=dict)
    lanes_run: list[str] = field(default_factory=list)
    lane_sizes: dict[str, int] = field(default_factory=dict)


# Model inference (query encoders, cross-encoder) runs on one dedicated thread: never on the event
# loop (a 1 s CPU rerank would stall every other request, /health included), and never on several
# threads at once (torch already parallelises internally; concurrent MPS calls are not safe).
# Requests queue here instead, which is the backpressure point under load.
_INFER = ThreadPoolExecutor(max_workers=1, thread_name_prefix="inference")


async def _infer(fn, *args, timings=None, stage=None):
    submitted = time.perf_counter()

    def run():
        started = time.perf_counter()
        result = fn(*args)
        return result, (started - submitted) * 1000, (time.perf_counter() - started) * 1000

    result, queue_ms, compute_ms = await asyncio.get_running_loop().run_in_executor(_INFER, run)
    if timings is not None:
        timings[f"{stage}_queue"] = queue_ms
        timings[f"{stage}_compute"] = compute_ms
    return result


async def _own(fn, *args):
    async with get_sessionmaker()() as cs:
        return await fn(cs, *args)


def _encode(p: QueryPlan, on: dict[str, bool], temporal_model: str | None = None) -> dict[str, np.ndarray]:
    from scenepeek.ml import siglip, text_embed

    vecs: dict[str, np.ndarray] = {}
    if on["text"]:
        vecs["text"] = text_embed.embed_query(p.speech_q)
    if on["visual"]:
        vecs["visual"] = siglip.embed_text(p.visual_q)
    if on.get("temporal"):
        from scenepeek.ml.video import get_encoder

        vecs["temporal"] = get_encoder(temporal_model).embed_text(p.visual_q)
    if on["caption"]:
        # captions are indexed with the text model, so the caption query uses it too
        if p.visual_q == p.speech_q and "text" in vecs:
            vecs["caption"] = vecs["text"]
        else:
            vecs["caption"] = text_embed.embed_query(p.visual_q)
    return vecs


async def _empty():
    return []


async def _join_lanes(*operations):
    # An admitted request owns its lane sessions until all children have exited.
    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(operation) for operation in operations]
    return [task.result() for task in tasks]


async def search(s: AsyncSession, query: str, opts: SearchOptions | None = None) -> SearchResult:
    opts = opts or SearchOptions()
    cfg = opts.resolve()
    timings: dict[str, float] = {}
    t_all = time.perf_counter()

    t0 = time.perf_counter()
    p = await asyncio.to_thread(plan, query, opts.weights, cfg)  # may call a local LLM over HTTP
    timings["plan"] = (time.perf_counter() - t0) * 1000

    # a lane with weight 0 is skipped entirely: no encode, no query, no signal leaking into rerank
    on = {
        m: p.weights.get(m, 0.0) > 0
        for m in ("text", "visual", "lexical", "ocr", "caption", "temporal", "dense")
    }

    t0 = time.perf_counter()
    enc = dict(on)
    enc["visual"] = enc["visual"] or on["dense"]
    if cfg.localizer == "dense":
        enc["visual"] = True
        enc["text"] = enc["text"] or cfg.localize_evidence.get("text", 0.0) > 0
    if cfg.localizer == "tempo":  # the learned stage reads frames and transcripts for every query
        enc["visual"] = enc["text"] = True
    qv = await _infer(_encode, p, enc, cfg.models.get("temporal"), timings=timings, stage="encode")
    timings["encode"] = (time.perf_counter() - t0) * 1000

    k = cfg.candidates
    vids = opts.video_ids
    t0 = time.perf_counter()
    # each lane gets its own session so the queries truly run in parallel
    from scenepeek.ml.versions import short

    temporal_key = short(cfg.models.get("temporal", ""))
    text_c, vis_c, lex_c, ocr_c, cap_c, tmp_c, dense_c = await _join_lanes(
        _own(cand.by_text_vector, qv["text"], k, vids) if on["text"] else _empty(),
        _own(cand.by_visual_vector, qv["visual"], k, vids) if on["visual"] else _empty(),
        _own(cand.by_lexical, p.lexical_terms, p.exact_phrases, k, vids) if on["lexical"] else _empty(),
        _own(cand.by_ocr, p.ocr_q, p.lexical_terms, p.exact_phrases, k, vids, cfg.ocr_trgm_threshold)
        if on["ocr"]
        else _empty(),
        _own(cand.by_caption, qv["caption"], k, vids) if on["caption"] else _empty(),
        _own(cand.by_temporal, qv["temporal"], k, temporal_key, vids) if on["temporal"] else _empty(),
        _own(cand.by_dense, qv["visual"], k, vids) if on["dense"] else _empty(),
    )
    timings["candidates"] = (time.perf_counter() - t0) * 1000
    lists = {
        "text": text_c,
        "visual": vis_c,
        "lexical": lex_c,
        "ocr": ocr_c,
        "caption": cap_c,
        "temporal": tmp_c,
        "dense": dense_c,
    }
    lanes_run = [m for m, flag in on.items() if flag]
    lane_sizes = {lane: len(lists[lane]) for lane in lanes_run}

    t0 = time.perf_counter()
    fused = fuse(lists, p.weights, cfg.fusion, cfg.rrf_k)
    timings["fuse"] = (time.perf_counter() - t0) * 1000
    total = len(fused)
    if not fused:
        return SearchResult(
            p, [], _finish(timings, t_all), 0, config=cfg, lanes_run=lanes_run, lane_sizes=lane_sizes
        )

    # hydrate top candidates (enough for rerank + dedup headroom)
    top_n = max(cfg.rerank_top_k, opts.limit * 4)
    head = fused[:top_n]
    seg_rows = {
        seg.id: seg
        for seg in await s.scalars(select(Segment).where(Segment.id.in_([f.segment_id for f in head])))
    }
    videos = {
        v.id: v
        for v in await s.scalars(
            select(Video).where(Video.id.in_({seg.video_id for seg in seg_rows.values()}))
        )
    }

    rr: dict[uuid.UUID, float] = {}
    if cfg.rerank:
        from scenepeek.ml.reranker import rerank_scores

        t0 = time.perf_counter()
        cands = [f for f in head[: cfg.rerank_top_k] if f.segment_id in seg_rows]
        passages = [_passage(seg_rows[f.segment_id], cfg.caption_in_rerank_passage) for f in cands]
        for f, r in zip(cands, await _infer(rerank_scores, p.speech_q, passages, cfg.reranker), strict=True):
            rr[f.segment_id] = float(r)
            f.signals["_rerank"] = float(r)
        timings["rerank"] = (time.perf_counter() - t0) * 1000
    scored = _final_scores(head, p, cfg, rr)

    t0 = time.perf_counter()
    hits = []
    for f in head:
        if f.segment_id not in seg_rows:
            continue
        seg = seg_rows[f.segment_id]
        span = (seg.start_s, seg.end_s)
        if cfg.span_mode == "window" and "temporal" in f.spans:
            span = f.spans["temporal"]
        hits.append(Hit(f.segment_id, seg.video_id, span[0], span[1], scored[f.segment_id]))
    hits.sort(key=lambda h: h.score, reverse=True)
    if cfg.localizer == "tempo":
        t0 = time.perf_counter()
        order_hits = await _phase1_order(s, fused[:200], p, cfg, rr)
        out = await _tempo_localized(s, query, order_hits, seg_rows, videos, qv, cfg, opts, dense_c)
        timings["localize"] = (time.perf_counter() - t0) * 1000
        lanes = await _lane_lists(s, fused, lists.keys()) if opts.debug else None
        return SearchResult(
            p,
            out,
            _finish(timings, t_all),
            total,
            lanes,
            config=cfg,
            lanes_run=lanes_run,
            lane_sizes=lane_sizes,
        )
    if cfg.localizer == "dense":
        t0 = time.perf_counter()
        traces: dict[uuid.UUID, list[tuple[float, float]]] = {}
        out = await _localized(
            s, hits, seg_rows, videos, qv, cfg, opts, rr, traces=traces if opts.include_visual_trace else None
        )
        timings["localize"] = (time.perf_counter() - t0) * 1000
        lanes = await _lane_lists(s, fused, lists.keys()) if opts.debug else None
        return SearchResult(
            p,
            out,
            _finish(timings, t_all),
            total,
            lanes,
            config=cfg,
            visual_traces=traces,
            lanes_run=lanes_run,
            lane_sizes=lane_sizes,
        )
    cap = None if (vids and len(vids) == 1) else cfg.max_hits_per_video
    kept = suppress(hits, cfg.dedup_window_s, cap)[: opts.limit]
    timings["dedup"] = (time.perf_counter() - t0) * 1000

    out = []
    sig_by_id = {f.segment_id: f for f in head}
    for h in kept:
        seg = seg_rows[h.segment_id]
        f = sig_by_id[h.segment_id]
        signals = {m.lstrip("_"): round(v, 4) for m, v in f.signals.items()}
        signals["fused"] = round(f.fused, 4)
        out.append(ResultHit(seg, videos[seg.video_id], h.start_s, h.end_s, round(h.score, 4), signals))
    lanes = await _lane_lists(s, fused, lists.keys()) if opts.debug else None
    return SearchResult(
        p, out, _finish(timings, t_all), total, lanes, config=cfg, lanes_run=lanes_run, lane_sizes=lane_sizes
    )


def _vec(v: np.ndarray) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"


def _paint(ts: np.ndarray, spans: list[tuple[float, float, float]], fill: float) -> np.ndarray:
    """Piecewise-constant per-second curve from (start, end, value) intervals (best value wins)."""
    out = np.full(ts.size, fill, dtype=np.float32)
    for a, b, v in spans:
        m = (ts >= a - 1e-6) & (ts < b)
        out[m] = np.maximum(out[m], v)
    return out


async def _localized(
    s, hits, seg_rows, videos, qv, cfg: SearchConfig, opts: SearchOptions, rr, *, traces=None
) -> list:
    """Re-localise inside the best videos of the segment ranking (localizer = dense)."""
    from scenepeek.search.localize import localize

    order: list[uuid.UUID] = []
    vscore: dict[uuid.UUID, float] = {}
    for h in hits:
        if h.video_id not in vscore:
            order.append(h.video_id)
            vscore[h.video_id] = h.score
    order = order[: cfg.localize_videos]
    if not order:
        return []
    rows = (
        await s.execute(
            text(
                "SELECT video_id, t_s, 1 - (embedding <=> CAST(:q AS halfvec)) FROM dense_frames "
                "WHERE video_id = ANY(:v) ORDER BY video_id, t_s"
            ),
            {"q": _vec(qv["visual"]), "v": order},
        )
    ).all()
    curves: dict[uuid.UUID, tuple[list, list]] = {}
    for vid, t, sim in rows:
        c = curves.setdefault(vid, ([], []))
        c[0].append(t)
        c[1].append(sim)
    sim_sql = "1 - (text_embedding <=> CAST(:q AS vector))" if "text" in qv else "NULL"
    segs = (
        await s.execute(
            text(f"SELECT id, video_id, start_s, end_s, {sim_sql} FROM segments WHERE video_id = ANY(:v)"),
            {"q": _vec(qv["text"]), "v": order} if "text" in qv else {"v": order},
        )
    ).all()
    by_video: dict[uuid.UUID, list] = {}
    for row in segs:
        by_video.setdefault(row[1], []).append(row)

    single = len(order) == 1
    per_video = opts.limit if single else cfg.max_hits_per_video
    vmax, vmin = max(vscore[v] for v in order), min(vscore[v] for v in order)
    cands = []  # (rank key, video id, start, end, span score)
    vnorms: dict = {}
    for vid in order:
        vnorm = vnorms[vid] = 1.0 if vmax - vmin < 1e-9 else (vscore[vid] - vmin) / (vmax - vmin)
        if vid not in curves:  # not densely indexed: keep its best segment hits
            for h in [h for h in hits if h.video_id == vid][:per_video]:
                cands.append(((vnorm, h.score), vid, h.start_s, h.end_s, h.score, h.segment_id))
            continue
        ts = np.asarray(curves[vid][0], dtype=np.float64)
        ev = {"visual": np.asarray(curves[vid][1], dtype=np.float32)}
        vsegs = by_video.get(vid, [])
        if cfg.localize_evidence.get("text", 0.0) > 0:
            ev["text"] = _paint(ts, [(a, b, float(v)) for _, _, a, b, v in vsegs if v is not None], 0.0)
        if cfg.localize_evidence.get("rerank", 0.0) > 0 and rr:
            vals = [(a, b, rr[i]) for i, _, a, b, _ in vsegs if i in rr]
            floor = min((v for *_, v in vals), default=0.0)
            ev["rerank"] = _paint(ts, vals, floor)
        for sp in localize(ts, ev, cfg.localize_evidence, cfg.span_delta, per_video, gate=cfg.localize_gate):
            cands.append(((vnorm, sp.score), vid, sp.start_s, sp.end_s, sp.score, None))
    if cfg.localize_mix > 0:  # video order also weighs how sharply its best span stands out
        peak = {}
        for c in cands:
            if c[5] is None:
                peak[c[1]] = max(peak.get(c[1], -np.inf), c[4])
        if peak:
            lo, hi = min(peak.values()), max(peak.values())
            cn = {v: 0.0 if hi - lo < 1e-9 else (p - lo) / (hi - lo) for v, p in peak.items()}
            cands = [((vnorms[c[1]] + cfg.localize_mix * cn.get(c[1], 0.0), c[0][1]), *c[1:]) for c in cands]
    cands.sort(key=lambda c: c[0], reverse=True)
    if cfg.localize_order == "interleave":  # each video's best span first, then the second-best, ...
        seen: dict = {}
        nth = [seen.__setitem__(c[1], seen.get(c[1], -1) + 1) or seen[c[1]] for c in cands]
        cands = [c for _, c in sorted(zip(nth, cands, strict=True), key=lambda x: x[0])]

    out = []
    for key, vid, a, b, sc, seg_id in cands[: opts.limit]:
        if seg_id is None:  # the segment that overlaps the span most carries transcript and thumbnail
            best = max(by_video.get(vid, []), key=lambda r: min(b, r[3]) - max(a, r[2]), default=None)
            seg_id = best[0] if best else None
        seg = seg_rows.get(seg_id) or (await s.get(Segment, seg_id) if seg_id else None)
        if seg is None:
            continue
        video = videos.get(vid) or await s.get(Video, vid)
        out.append(
            ResultHit(seg, video, a, b, round(float(key[0]), 4), {"span": round(sc, 4), "video": vscore[vid]})
        )
    if traces is not None:
        for vid in {hit.video.id for hit in out} & curves.keys():
            times, scores = curves[vid]
            # Keep response size bounded for long videos. Retain each bin's true max sample.
            stride = max(1, (len(times) + 599) // 600)
            indices = [
                max(range(i, min(i + stride, len(times))), key=scores.__getitem__)
                for i in range(0, len(times), stride)
            ]
            traces[vid] = [(times[i], round(scores[i], 5)) for i in indices]
    return out


async def _phase1_order(s, head200: list, p, cfg: SearchConfig, rr) -> list[Hit]:
    """The Phase 1 segment ranking over the first 200 fused segments (the order the learned stage
    takes its candidate videos from), read with a light query instead of hydrating segments."""
    rows = await s.execute(
        text("SELECT id, video_id, start_s, end_s FROM segments WHERE id = ANY(:ids)"),
        {"ids": [f.segment_id for f in head200]},
    )
    where = {r[0]: r[1:] for r in rows}
    scored = _final_scores(head200, p, cfg, rr)
    hits = [
        Hit(f.segment_id, *where[f.segment_id], scored[f.segment_id])
        for f in head200
        if f.segment_id in where
    ]
    hits.sort(key=lambda h: h.score, reverse=True)
    return hits


async def _frame_curves(s, videos: list, q_sig, P: np.ndarray, visual: bool = True) -> dict:
    """Per-video dense-frame curves as arrays (one row per video, aggregated in SQL): the visual
    cosine with the query and the K projection terms P (K, 768)."""
    exprs = ["array_agg(t_s ORDER BY t_s)"]
    if visual:
        exprs.append("array_agg(-(embedding <#> CAST(:q AS halfvec)) ORDER BY t_s)")
    exprs += [f"array_agg(-(embedding <#> CAST(:p{k} AS halfvec)) ORDER BY t_s)" for k in range(len(P))]
    params = {"v": videos, **{f"p{k}": _vec(P[k]) for k in range(len(P))}}
    if visual:
        params["q"] = _vec(q_sig)
    rows = (
        await s.execute(
            text(
                f"SELECT video_id, {', '.join(exprs)} FROM dense_frames "
                "WHERE video_id = ANY(:v) GROUP BY video_id"
            ),
            params,
        )
    ).all()
    from scenepeek.search import rescore

    out = {}
    for vid, ts, *cols in rows:
        t = np.asarray(ts, dtype=np.float64)
        vis = np.asarray(cols[0], dtype=np.float32) if visual else np.zeros(len(t), dtype=np.float32)
        pc = cols[1:] if visual else cols
        proj = np.asarray(pc, dtype=np.float32).T.reshape(len(t), len(P))
        out[vid] = rescore.VideoEvidence(t, vis, proj, [])
    return out


async def _tempo_localized(
    s, query: str, hits, seg_rows, videos, qv, cfg: SearchConfig, opts, dense_c
) -> list:
    """localizer = "tempo": learned re-ranking of candidate videos + learned localisation
    (search/rescore.py). Per-second terms are inner products computed in SQL, so the 768-d frame
    embeddings never leave the database."""
    from scenepeek.search import rescore, tempo, vscore
    from scenepeek.search.localize import Span

    tm = tempo.Tempo.load(cfg.tempo_model) if cfg.tempo_model else None  # None: peak-span rule
    vs = vscore.load(cfg.vscore_model) if cfg.vscore_model else None
    seg_vid: dict = {}
    if dense_c:
        rows = await s.execute(
            text("SELECT id, video_id FROM segments WHERE id = ANY(:ids)"),
            {"ids": [c.segment_id for c in dense_c]},
        )
        seg_vid = dict(rows.all())
    order_dense = [seg_vid[c.segment_id] for c in dense_c if c.segment_id in seg_vid]
    cands, rd, rn = rescore.candidates([h.video_id for h in hits], order_dense, cfg.rescore_videos)
    if not cands:
        return []
    q_sig, q_bge = qv["visual"], qv.get("text")
    K = tm.k if tm is not None else 0
    P = tm.proj_vectors(q_sig) if K else np.zeros((0, len(q_sig)), dtype=np.float32)
    # Two stages when the video order cannot depend on the temporal model (the scorer ignores its
    # features): rank on the plain visual curve, then fetch the K projection terms and run the
    # model only for the videos that will be shown. Same results, a fraction of the SQL.
    two_stage = K > 0 and vs is not None and not vs.uses(vscore.TEMPO)
    k_first = 0 if two_stage else K
    ev = await _frame_curves(s, cands, q_sig, P[:k_first])
    sim_sql = "-(text_embedding <#> CAST(:t AS vector))" if q_bge is not None else "NULL"
    seg_rows_all = (
        await s.execute(
            text(
                f"SELECT id, video_id, start_s, end_s, text, ocr_text, {sim_sql} FROM segments "
                "WHERE video_id = ANY(:v)"
            ),
            {"v": cands, **({"t": _vec(q_bge)} if q_bge is not None else {})},
        )
    ).all()
    by_video: dict = {}
    for row in seg_rows_all:
        by_video.setdefault(row[1], []).append(row)
    for vid, e in ev.items():
        e.segs = [
            {"start_s": a, "end_s": b, "text": tx or "", "ocr_text": oc or "", "text_sim": sim}
            for _, _, a, b, tx, oc, sim in by_video.get(vid, [])
        ]
    single = bool(opts.video_ids) and len(opts.video_ids) == 1
    per_video = opts.limit if single else cfg.max_hits_per_video
    ranked = rescore.rescore(
        query, q_sig, q_bge, cands, ev, rd, rn, None if two_stage else tm, vs, per_video,
        with_spans=not two_stage,
    )  # fmt: skip
    for r in ranked:  # not densely indexed: keep its best segment hits
        if r.video not in ev:
            r.spans = [Span(h.start_s, h.end_s, h.score) for h in hits if h.video_id == r.video][:per_video]
    if two_stage:  # the first opts.limit videos with spans are all interleave can show
        shown = [r for r in ranked if r.spans or r.video in ev][: opts.limit]
        need = [r.video for r in shown if r.video in ev]
        proj = await _frame_curves(s, need, q_sig, P, visual=False) if need else {}
        for r in shown:
            if r.video in ev:
                e = ev[r.video]
                e.proj = proj[r.video].proj
                r.spans = rescore.tempo_spans(query, q_sig, q_bge, e, tm, per_video)
    out = []
    for r, sp in rescore.interleave(ranked, opts.limit):
        a, b = sp.start_s, sp.end_s
        best = max(by_video.get(r.video, []), key=lambda x: min(b, x[3]) - max(a, x[2]), default=None)
        seg_id = best[0] if best else None
        seg = seg_rows.get(seg_id) or (await s.get(Segment, seg_id) if seg_id else None)
        if seg is None:
            continue
        video = videos.get(r.video) or await s.get(Video, r.video)
        out.append(
            ResultHit(
                seg, video, a, b, round(r.score, 4), {"span": round(sp.score, 4), "video": round(r.score, 4)}
            )
        )
    return out


async def _lane_lists(s: AsyncSession, fused: list, lane_names) -> dict[str, list[Hit]]:
    """Per-lane ranked Hit lists rebuilt from the ranks fusion already recorded (no lane re-runs)."""
    ids = [f.segment_id for f in fused]
    rows = await s.execute(
        select(Segment.id, Segment.video_id, Segment.start_s, Segment.end_s).where(Segment.id.in_(ids))
    )
    span = {r.id: (r.video_id, r.start_s, r.end_s) for r in rows}
    lanes: dict[str, list[Hit]] = {}
    for lane in lane_names:
        ranked = sorted((f for f in fused if lane in f.ranks), key=lambda f: f.ranks[lane])
        lanes[lane] = [
            Hit(f.segment_id, *span[f.segment_id], f.signals.get(lane, 0.0))
            for f in ranked
            if f.segment_id in span
        ]
    return lanes


def _final_scores(head: list[Fused], p: QueryPlan, cfg: SearchConfig, rr: dict[uuid.UUID, float]) -> dict:
    """final = mix.rerank*rerank + mix.fused*fused_norm + mix.visual*w_visual*visual_norm, with
    `rr` the cross-encoder scores of the reranked head (empty when rerank is off).

    The visual term is scaled by the plan's visual weight so a weight of 0 (e.g. a
    text-only ablation) contributes nothing; otherwise a "text only" run would still
    be quietly ranked by SigLIP.
    """
    mix = cfg.final_mix
    max_f = max(f.fused for f in head) or 1.0
    w_vis = max(p.weights.get(lane, 0.0) for lane in cfg.visual_term_lanes)
    vis_coef = mix["visual"] * min(1.0, max(0.0, w_vis))
    norms = {}
    for lane in cfg.visual_term_lanes:
        if p.weights.get(lane, 0.0) <= 0:
            continue
        vals = [f.signals[lane] for f in head if lane in f.signals]
        if vals:
            norms[lane] = (min(vals), max(vals))

    def vnorm(f: Fused) -> float:
        """Best min-max-normalised visual evidence across the frame and temporal lanes."""
        best = 0.0
        for lane, (lo, hi) in norms.items():
            v = f.signals.get(lane)
            if v is None:
                continue
            best = max(best, (v - lo) / (hi - lo) if hi > lo else 1.0)
        return best

    scores: dict = {}
    for f in head:
        base = mix["fused"] * (f.fused / max_f) + vis_coef * vnorm(f)
        if f.segment_id in rr:
            scores[f.segment_id] = mix["rerank"] * rr[f.segment_id] + base
        else:
            scores[f.segment_id] = base * (1.0 if not cfg.rerank else 0.9)
    return scores


def _passage(seg: Segment, with_caption: bool = False) -> str:
    t = seg.text or ""
    if seg.ocr_text:
        t += "\n[on screen] " + seg.ocr_text.replace("\n", " ")
    if seg.caption_text and with_caption:
        t += "\n[visual] " + seg.caption_text
    return t[:1500]


def _finish(timings: dict[str, float], t_all: float) -> dict[str, float]:
    timings["total"] = (time.perf_counter() - t_all) * 1000
    for stage, ms in timings.items():
        SEARCH_LATENCY.labels(stage=stage).observe(ms / 1000)
    record_sample("search.total", timings["total"])
    return {k: round(v, 1) for k, v in timings.items()}


def highlight(text: str, terms: list[str], max_len: int = 320) -> str:
    """HTML-escaped snippet with query terms wrapped in <mark>, centred on the first match."""
    if not text:
        return ""
    pat = (
        re.compile("|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True)), re.I)
        if terms
        else None
    )
    if pat and len(text) > max_len:
        m = pat.search(text)
        if m:
            start = max(0, m.start() - max_len // 3)
            text = (
                ("…" if start else "")
                + text[start : start + max_len]
                + ("…" if start + max_len < len(text) else "")
            )
        else:
            text = text[:max_len] + "…"
    elif len(text) > max_len:
        text = text[:max_len] + "…"
    esc = html.escape(text)
    if pat:
        esc = pat.sub(lambda m: f"<mark>{m.group(0)}</mark>", esc)
    return esc
