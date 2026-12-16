"""Corpus-scope ranking data for the learned video scorer (dev / train specs only).

For each query of a corpus-scope spec, runs the Phase 1 candidate stage (every lane's top 200,
weighted fusion with the default weights and the final visual term), and records the candidate
videos a re-scorer would see: the first N distinct videos of the default order, unioned with the
first N of the dense lane, each with its rank in both lists (None = absent). Per-video evidence for
every corpus video (1 fps SigLIP frames, segments) is cached alongside, so a scorer can be trained
and evaluated offline on exactly the inputs serving would give it.

    backend/.venv/bin/python scripts/phase2_rank_data.py SPEC [--n 20]
    -> data/features/rank/<spec name>.pkl  {"queries": [...], "videos": {key: {...}}}
"""

import argparse
import asyncio
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np
from phase2_data import corpus_evidence
from phase2_lane_anomaly import replay
from scenepeek.core.db import get_sessionmaker
from scenepeek.eval import experiment as ex
from scenepeek.ml import text_embed
from scenepeek.search import candidates as cand
from scenepeek.search import service
from scenepeek.search.planner import plan
from sqlalchemy import text

OUT = ROOT / "data/features/rank"


def distinct(order: list[str], n: int) -> list[str]:
    seen: list[str] = []
    for v in order:
        if v not in seen:
            seen.append(v)
            if len(seen) == n:
                break
    return seen


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--n", type=int, default=20)
    a = ap.parse_args()
    spec = ex.ExperimentSpec.from_yaml(ROOT / a.spec)
    ex.check_role(spec, False)
    cfg = service.SearchOptions(config=None).resolve()
    with ex._sync_session() as s:
        qs, qvids, _ = ex.load_queries(s, spec)
        corpus = ex.resolve_corpus(s, spec, qvids)
        key = {str(k): v for k, v in ex._key_of(corpus).items()}
        seg_video = {r[0]: key[str(r[1])] for r in s.execute(
            text("SELECT id, video_id FROM segments WHERE video_id = ANY(:v)"), {"v": corpus})}  # fmt: skip
        videos = corpus_evidence(s, corpus, key)
    sm = get_sessionmaker()
    on = {
        m: m in ("text", "visual")
        for m in ("text", "visual", "lexical", "ocr", "caption", "temporal", "dense")
    }
    out = []
    for i, q in enumerate(qs):
        p = plan(q.text, None, cfg)
        qv = service._encode(p, on, None)
        async with sm() as s:
            lists = {
                "text": await cand.by_text_vector(s, qv["text"], 200, corpus),
                "visual": await cand.by_visual_vector(s, qv["visual"], 200, corpus),
                "lexical": await cand.by_lexical(s, p.lexical_terms, p.exact_phrases, 200, corpus),
                "ocr": await cand.by_ocr(s, p.ocr_q, p.lexical_terms, p.exact_phrases, 200, corpus, cfg.ocr_trgm_threshold),
                "dense": await cand.by_dense(s, qv["visual"], 200, corpus),
            }  # fmt: skip
        w = {
            m: x for m, x in p.weights.items() if m in lists and x > 0
        }  # the router's weights, as served
        default = distinct(
            replay(lists, seg_video, w, "visual" if "visual" in w else None), a.n
        )
        dense = distinct(
            [
                seg_video[c.segment_id]
                for c in lists["dense"]
                if c.segment_id in seg_video
            ],
            a.n,
        )
        cands = list(dict.fromkeys(default + dense))
        out.append({
            "qid": q.key, "text": q.text, "modality": q.modality, "q_sig": qv["visual"].astype(np.float32),
            "q_bge": text_embed.embed_query(p.speech_q).astype(np.float32),
            "gt": sorted({r.video for r in q.relevant}), "weights": w, "windows": [(r.video, r.start_s, r.end_s) for r in q.relevant],
            "cands": cands, "rank_default": {v: j for j, v in enumerate(default)},
            "rank_dense": {v: j for j, v in enumerate(dense)},
        })  # fmt: skip
        if (i + 1) % 50 == 0:
            print(f"{i + 1}/{len(qs)}", flush=True)
    recall = np.mean([any(v in o["cands"] for v in o["gt"]) for o in out])
    d1 = np.mean(
        [
            bool(o["rank_default"])
            and min(o["rank_default"], key=o["rank_default"].get) in o["gt"]
            for o in out
        ]
    )
    print(
        f"{len(out)} queries, {len(videos)} corpus videos; candidate recall {recall:.3f}; default video@1 {d1:.3f}"
    )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{spec.name}.pkl").write_bytes(
        pickle.dumps({"queries": out, "videos": videos, "n": a.n}, protocol=5)
    )


if __name__ == "__main__":
    asyncio.run(main())
