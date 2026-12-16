"""Why does replacing the keyframe lane with the every-second lane hurt video ranking? (dev only)

Fetches every lane's candidate list once per dev query (corpus scope, the dev corpus spec), then
replays fusion offline under controlled variants, scoring video@1 / video@10 of the fused ranking:
    each lane alone; text lanes + keyframe; text lanes + dense; each with / without the final
    visual term (0.2 x weight x min-max visual signal, which reads only keyframe/temporal lanes).
Also reports per-lane: distinct videos in the top 200, and the right video's rank in that lane.

    backend/.venv/bin/python scripts/phase2_lane_anomaly.py -> eval/results/phase2/lane_anomaly.json
"""

import asyncio
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from scenepeek.core.db import get_sessionmaker
from scenepeek.eval import experiment as ex
from scenepeek.search import candidates as cand
from scenepeek.search import service
from scenepeek.search.fusion import fuse
from scenepeek.search.planner import plan
from sqlalchemy import text

SPEC = ROOT / "eval/experiments/phase1/corpus_interleave.yaml"
LANES = ("text", "lexical", "ocr", "visual", "dense")


def video_rank(order: list[str], gt: set[str]) -> int | None:
    seen: list[str] = []
    for v in order:
        if v not in seen:
            seen.append(v)
            if v in gt:
                return len(seen)
    return None


def replay(
    lists, seg_video, weights, vis_lane: str | None, vis_coef: float = 0.2
) -> list[str]:
    fused = fuse({m: lists[m] for m in weights}, weights, "weighted")
    if not fused:
        return []
    head = fused[:200]
    mx = max(f.fused for f in head) or 1.0
    lo = hi = None
    if vis_lane:
        vals = [f.signals[vis_lane] for f in head if vis_lane in f.signals]
        lo, hi = (min(vals), max(vals)) if vals else (None, None)

    def score(f):
        s = 0.3 * f.fused / mx
        if vis_lane and lo is not None and vis_lane in f.signals:
            s += (
                vis_coef
                * min(1.0, weights[vis_lane])
                * ((f.signals[vis_lane] - lo) / (hi - lo) if hi > lo else 1.0)
            )
        return s

    head.sort(key=score, reverse=True)
    return [seg_video[f.segment_id] for f in head if f.segment_id in seg_video]


async def main() -> None:
    spec = ex.ExperimentSpec.from_yaml(SPEC)
    cfg = service.SearchOptions(config=None).resolve()
    with ex._sync_session() as s:
        qs, qvids, _ = ex.load_queries(s, spec)
        corpus = ex.resolve_corpus(s, spec, qvids)
        key = {str(k): v for k, v in ex._key_of(corpus).items()}
        seg_video = {r[0]: key[str(r[1])] for r in s.execute(
            text("SELECT id, video_id FROM segments WHERE video_id = ANY(:v)"), {"v": corpus})}  # fmt: skip
    variants = {
        "keyframe alone": ({"visual": 1.0}, None),
        "dense alone": ({"dense": 1.0}, None),
        "text lanes alone": ({"text": 1.0, "lexical": 0.8, "ocr": 0.6}, None),
        "text + keyframe, visual term": ({"text": 1.0, "lexical": 0.8, "ocr": 0.6, "visual": 0.8}, "visual"),
        "text + keyframe, no visual term": ({"text": 1.0, "lexical": 0.8, "ocr": 0.6, "visual": 0.8}, None),
        "text + dense, no visual term (the swap)": ({"text": 1.0, "lexical": 0.8, "ocr": 0.6, "dense": 0.8}, None),
        "text + dense, visual term on dense": ({"text": 1.0, "lexical": 0.8, "ocr": 0.6, "dense": 0.8}, "dense"),
        "text + keyframe + dense, visual term (default)": (
            {"text": 1.0, "lexical": 0.8, "ocr": 0.6, "visual": 0.8, "dense": 0.8}, "visual"),
    }  # fmt: skip
    ranks = {v: [] for v in variants}
    lane_stats = {m: {"videos_in_top200": [], "gt_video_rank": []} for m in LANES}
    sm = get_sessionmaker()
    for q in qs:
        p = plan(q.text, None, cfg)
        qv = service._encode(
            p,
            {
                m: m in ("text", "visual")
                for m in (
                    "text",
                    "visual",
                    "lexical",
                    "ocr",
                    "caption",
                    "temporal",
                    "dense",
                )
            },
            None,
        )
        async with sm() as s:
            lists = {
                "text": await cand.by_text_vector(s, qv["text"], 200, corpus),
                "visual": await cand.by_visual_vector(s, qv["visual"], 200, corpus),
                "lexical": await cand.by_lexical(s, p.lexical_terms, p.exact_phrases, 200, corpus),
                "ocr": await cand.by_ocr(s, p.ocr_q, p.lexical_terms, p.exact_phrases, 200, corpus, cfg.ocr_trgm_threshold),
                "dense": await cand.by_dense(s, qv["visual"], 200, corpus),
            }  # fmt: skip
        gt = {r.video for r in q.relevant}
        for m in LANES:
            vs = [
                seg_video[c.segment_id] for c in lists[m] if c.segment_id in seg_video
            ]
            lane_stats[m]["videos_in_top200"].append(len(set(vs)))
            lane_stats[m]["gt_video_rank"].append(video_rank(vs, gt))
        for name, (w, vis) in variants.items():
            ranks[name].append(video_rank(replay(lists, seg_video, w, vis), gt))
    n = len(qs)
    out = {
        "n": n,
        "note": "fused-order video ranks; localisation/interleave not applied",
        "variants": {},
        "lanes": {},
    }
    for name, r in ranks.items():
        out["variants"][name] = {
            f"video@{k}": sum(1 for x in r if x and x <= k) / n for k in (1, 5, 10)
        }
    for m, st in lane_stats.items():
        r = st["gt_video_rank"]
        out["lanes"][m] = {
            "median_videos_in_top200": statistics.median(st["videos_in_top200"]),
            "video@1_alone": sum(1 for x in r if x == 1) / n,
            "gt_video_found_in_top200": sum(1 for x in r if x) / n,
        }
    dest = ROOT / "eval/results/phase2/lane_anomaly.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=1))
    for name, v in out["variants"].items():
        print(f"{name:<48} " + " ".join(f"{k}={x:.3f}" for k, x in v.items()))
    for m, v in out["lanes"].items():
        print(f"lane {m:<8} {v}")


if __name__ == "__main__":
    asyncio.run(main())
