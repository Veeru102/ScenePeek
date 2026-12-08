"""Phase 0, B1: how many candidates the vector lanes actually return, and how good they are.

For every query of an eval spec this runs the dense-text and visual lane SQL (the same as
search/candidates.py) under three settings:
  before  pgvector defaults (hnsw.ef_search = 40, no iterative scan): the pre-fix behaviour
  after   ef_search = rows, iterative_scan = strict_order: the fix
  exact   index scans disabled: the exact top-k, as the reference
It reports the rows returned and recall@{10,k} against exact, and saves the planner's choice.

    backend/.venv/bin/python scripts/phase0_lane_depth.py ../eval/experiments/human.yaml
"""

import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from scenepeek.eval import experiment as ex
from scenepeek.ml import siglip, text_embed
from sqlalchemy import text

K = 200
UNFILTERED = "--unfiltered" in sys.argv
TEXT = """SELECT s.id FROM segments s WHERE s.text_embedding IS NOT NULL {f}
          ORDER BY s.text_embedding <=> CAST(:q AS vector) LIMIT :k"""
VISUAL = """SELECT f.segment_id FROM (SELECT segment_id, visual_embedding FROM frames
            WHERE visual_embedding IS NOT NULL {f} ORDER BY visual_embedding <=> CAST(:q AS vector)
            LIMIT :kf) f GROUP BY f.segment_id
            ORDER BY MAX(1 - (f.visual_embedding <=> CAST(:q AS vector))) DESC LIMIT :k"""
SETTINGS = {
    "before": [],
    "after": [
        "SET LOCAL hnsw.ef_search = {ef}",
        "SET LOCAL hnsw.iterative_scan = strict_order",
    ],
    "exact": ["SET LOCAL enable_indexscan = off", "SET LOCAL enable_bitmapscan = off"],
}


def lane(s, sql: str, q, vids, setting: str, rows: int) -> tuple[list, str]:
    f = "AND video_id = ANY(:vids)" if vids is not None else ""
    stmt = sql.format(
        f=f.replace("video_id", "s.video_id") if "segments s" in sql else f
    )
    for x in SETTINGS[setting]:
        s.execute(text(x.format(ef=min(1000, max(40, rows)))))
    params = {
        "q": "[" + ",".join(f"{v:.6f}" for v in q) + "]",
        "k": K,
        "kf": K * 3,
        "vids": vids,
    }
    plan = "\n".join(r[0] for r in s.execute(text("EXPLAIN " + stmt), params))
    ids = [r[0] for r in s.execute(text(stmt), params)]
    s.rollback()
    return ids, (
        "hnsw"
        if re.search(r"Index Scan using ix_\w+_(text|visual)_embedding", plan)
        else "exact"
    )


def main(spec_path: str) -> None:
    spec = ex.ExperimentSpec.from_yaml(spec_path)
    with ex._sync_session() as s:
        qs, vids, _ = ex.load_queries(s, spec)
        key_of = ex._key_of(vids)
        by_key = {v: k for k, v in key_of.items()}
        res = {"text": [], "visual": []}
        for q in qs:
            if (
                UNFILTERED
            ):  # whole-library search: no video filter, the case B1 is about
                scope = None
            else:
                scope = [by_key[q.video_key]] if spec.scope == "video" else list(vids)
            for name, sql, emb, rows in (
                ("text", TEXT, text_embed.embed_query(q.text), K),
                ("visual", VISUAL, siglip.embed_text(q.text), K * 3),
            ):
                got = {st: lane(s, sql, emb, scope, st, rows) for st in SETTINGS}
                exact = got["exact"][0]
                rec = {}
                for st in ("before", "after"):
                    ids, plan = got[st]
                    rec[st] = {
                        "rows": len(ids),
                        "plan": plan,
                        "recall@10": len(set(ids[:10]) & set(exact[:10]))
                        / max(1, min(10, len(exact))),
                        f"recall@{K}": len(set(ids) & set(exact)) / max(1, len(exact)),
                    }
                res[name].append({"query": q.key, "exact_rows": len(exact), **rec})
    summary = {}
    for name, rows in res.items():
        summary[name] = {
            "exact_rows_mean": statistics.mean(r["exact_rows"] for r in rows)
        }
        for st in ("before", "after"):
            summary[name][st] = {
                k: statistics.mean(r[st][k] for r in rows)
                for k in ("rows", "recall@10", f"recall@{K}")
            }
            summary[name][st]["hnsw_share"] = statistics.mean(
                r[st]["plan"] == "hnsw" for r in rows
            )
    out = {
        "spec": spec.name,
        "scope": spec.scope,
        "n_queries": len(qs),
        "k": K,
        "summary": summary,
        "per_query": res,
    }
    dest = (
        ROOT
        / f"eval/results/phase0/lane_depth_{spec.name}{'_unfiltered' if UNFILTERED else ''}.json"
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
