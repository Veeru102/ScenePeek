"""Paired bootstrap (+ Holm) between online reports on the same queries.

    backend/.venv/bin/python scripts/phase2_paired.py BASE.json OTHER.json [...] --metrics c@1 cmrr
        [--cluster]

--cluster resamples whole source videos (chapters: the query's video; QVHighlights: the clip's
YouTube source video), since queries of one video are not independent.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from scenepeek.datasets.qvhighlights import parse_vid
from scenepeek.eval.report import cluster_bootstrap_test, holm, paired_bootstrap_test

QVH = Path(__file__).resolve().parents[1] / "data/qvhighlights"


def qvh_sources() -> dict[str, str]:
    out = {}
    for f in QVH.glob("highlight_*_release.jsonl"):
        with open(f) as fh:
            for line in fh:
                r = json.loads(line)
                out[str(r["qid"])] = parse_vid(r["vid"])[0]
    return out


def cluster_of(q: dict, sources: dict[str, str]) -> str:
    qid = str(q["id"])
    return qid.split("#")[0] if "#" in qid else sources.get(qid, qid)


def per_query(path: str) -> tuple[str, dict]:
    with open(path) as f:
        d = json.load(f)
    return d["name"], {q["query_id"]: q for q in d["queries"]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("others", nargs="+")
    ap.add_argument("--metrics", nargs="+", default=["c@1", "cmrr"])
    ap.add_argument("--cluster", action="store_true")
    a = ap.parse_args()
    sources = qvh_sources() if a.cluster else {}
    bname, base = per_query(a.base)
    rows = []
    for path in a.others:
        name, other = per_query(path)
        keys = sorted(set(base) & set(other))
        for m in a.metrics:
            diffs = [other[k][m] - base[k][m] for k in keys]
            if a.cluster:
                cl = [cluster_of(base[k], sources) for k in keys]
                mean, lo, hi, p = cluster_bootstrap_test(diffs, cl)
            else:
                mean, lo, hi, p = paired_bootstrap_test(diffs)
            rows.append((name, m, mean, lo, hi, p, len(keys)))
    adj = holm([r[5] for r in rows])
    for (name, m, mean, lo, hi, p, n), ph in zip(rows, adj, strict=True):
        print(
            f"{name} - {bname} {m}: {mean:+.3f} [{lo:+.3f},{hi:+.3f}] p={p:.4f} p_holm={ph:.4f} n={n}"
        )


if __name__ == "__main__":
    main()
