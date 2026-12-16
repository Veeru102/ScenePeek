"""Learned second stage: re-rank candidate videos and localise inside them (localizer = "tempo").

Pure computation over inputs the service fetches (no database access here, so it is unit-testable
and identical to the offline evaluation in scripts/phase2_rank_eval.py):

    candidates   first N videos of the Phase 1 order, unioned with the first N of the dense lane
    evidence     per video: seconds, SigLIP similarity, the tempo model's projected terms, segments
    tempo        per-second logits -> spans (peak-span decoding of the logit curve)
    vscore       one score per video from curve statistics + first-stage ranks (learned, listwise)
"""

from dataclasses import dataclass

import numpy as np

from scenepeek.search import evidence, localize, tempo, vscore


@dataclass
class VideoEvidence:
    ts: np.ndarray  # (T,) seconds, ascending
    vis: np.ndarray  # (T,) frame . query (cosine)
    proj: np.ndarray  # (T, K) frame . (P_k * query)
    segs: list[dict]  # start_s, end_s, text, ocr_text, text_sim (bge cosine or None)


@dataclass
class Ranked:
    video: object
    score: float
    spans: list[localize.Span]


def candidates(order_default: list, order_dense: list, n: int) -> tuple[list, dict, dict]:
    """Union of the first n distinct videos of both orders, and each video's rank in them."""

    def first(order):
        seen: dict = {}
        for v in order:
            if v not in seen:
                seen[v] = len(seen)
                if len(seen) == n:
                    break
        return seen

    rd, rn = first(order_default), first(order_dense)
    return list(dict.fromkeys([*rd, *rn])), rd, rn


PEAK_DELTA = 0.5  # the Phase 1 dense localiser's delta


def rescore(
    query: str,
    q_sig: np.ndarray,
    q_bge: np.ndarray | None,
    cands: list,
    ev: dict,
    rank_default: dict,
    rank_dense: dict,
    tm: tempo.Tempo | None,
    vs: vscore.Scorer | None,
    per_video: int,
    with_spans: bool = True,
) -> list[Ranked]:
    """Videos ordered by the learned score (or kept in Phase 1 order when vs is None), each with
    its spans. A candidate without dense frames keeps no spans (the caller falls back to segments).
    Without a temporal model, spans come from the Phase 1 peak-span rule on the raw visual curve
    (and the tempo features repeat the visual ones). with_spans=False skips localisation (the
    caller localises only the videos it will show: see tempo_spans)."""
    rows, spans = [], {}
    for v in cands:
        rk = vscore.ranks(rank_default.get(v), rank_dense.get(v))
        e = ev.get(v)
        if e is None or not len(e.ts):
            rows.append(np.concatenate([np.full(len(vscore.EVIDENCE), np.nan, dtype=np.float32), rk]))
            spans[v] = []
            continue
        seg = evidence.segment_curves(e.ts, e.segs, query, q_bge)
        if tm is None:
            logit = e.vis
            if with_spans:
                spans[v] = localize.localize(e.ts, {"visual": e.vis}, {"visual": 1.0}, PEAK_DELTA, per_video)
        else:
            logit = tm.curve(e.vis, e.proj, seg, q_sig, q_bge)
            if with_spans:
                spans[v] = localize.localize(e.ts, {"m": logit}, {"m": 1.0}, tm.meta["delta"], per_video)
        spans.setdefault(v, [])
        rows.append(np.concatenate([vscore.evidence(e.vis, logit, seg), rk]))
    if not cands:
        return []
    if vs is not None:
        scores = vs.score(np.stack(rows))
    else:  # Phase 1 order: default rank first, then dense-only candidates by dense rank
        big = len(cands) + 1
        scores = np.array([-(rank_default.get(v, big) + rank_dense.get(v, big) / (2 * big)) for v in cands])
    order = np.argsort(-scores, kind="stable")
    return [Ranked(cands[i], float(scores[i]), spans[cands[i]]) for i in order]


def tempo_spans(
    query: str, q_sig: np.ndarray, q_bge: np.ndarray | None, e: VideoEvidence, tm: tempo.Tempo, per_video: int
) -> list[localize.Span]:
    """The temporal model's spans for one video (e.proj must hold its K projection columns)."""
    seg = evidence.segment_curves(e.ts, e.segs, query, q_bge)
    logit = tm.curve(e.vis, e.proj, seg, q_sig, q_bge)
    return localize.localize(e.ts, {"m": logit}, {"m": 1.0}, tm.meta["delta"], per_video)


def interleave(ranked: list[Ranked], limit: int) -> list[tuple[Ranked, localize.Span]]:
    """Each video's best span first (in video order), then every video's second span, ..."""
    out: list[tuple[Ranked, localize.Span]] = []
    depth = max((len(r.spans) for r in ranked), default=0)
    for j in range(depth):
        for r in ranked:
            if j < len(r.spans):
                out.append((r, r.spans[j]))
                if len(out) == limit:
                    return out
    return out
