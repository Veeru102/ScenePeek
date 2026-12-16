"""Pre-registration 3 (eval/PROTOCOL.md): analysis of the Phase 2 held-out runs.

Reads the six reports written by
    scenepeek eval run -c eval/experiments/phase2/heldout/{qvh,chapters}_{a,s,p2}.yaml --unseal-heldout
and writes eval/results/heldout/prereg3_result.json. Paired by query id; cluster bootstrap over
source videos (10,000 resamples); Holm within each family. Fixed before any held-out run.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np
from phase2_paired import cluster_of, qvh_sources
from scenepeek.eval.report import cluster_bootstrap_test, holm

REPORTS = ROOT / "eval/reports"
OUT = ROOT / "eval/results/heldout/prereg3_result.json"

FAMILIES = {
    "primary": [("qvh", "p2", "a", "map"), ("chapters", "p2", "a", "c@1")],
    "secondary": [
        ("qvh", "p2", "a", "r1@0.5"),
        ("qvh", "p2", "a", "mrr"),
        ("chapters", "p2", "a", "cmrr"),
    ],
    "learned_vs_simple": [("qvh", "p2", "s", "map"), ("chapters", "p2", "s", "c@1")],
}
DESCRIPTIVE = ("r1@0.5", "r1@0.7", "map", "mrr", "hit@1", "hit@10", "c@1", "cmrr")


# --dry-run: the same analysis on the dev reports of the same configurations (tests this script)
DEV = {
    ("qvh", "a"): "phase2/online/p2_dev_corpus", ("qvh", "s"): "phase2/online/p2_dev_corpus_simple",
    ("qvh", "p2"): "phase2/online/p2_dev_corpus_qc_n10", ("chapters", "a"): "phase2/online/p2_chapters_dev",
    ("chapters", "s"): "phase2/online/p2_chapters_dev_simple",
    ("chapters", "p2"): "phase2/online/p2_chapters_dev_qc_n10",
}  # fmt: skip


def load(ds: str, arm: str, dry: bool) -> dict:
    path = (
        ROOT / f"eval/results/{DEV[(ds, arm)]}.json"
        if dry
        else REPORTS / f"p2_heldout_{ds}_{arm}.json"
    )
    with open(path) as f:
        d = json.load(f)
    assert d["role"] == ("dev" if dry else "heldout"), d["role"]
    return {q["query_id"]: q for q in d["queries"]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", metavar="OUT_JSON")
    a = ap.parse_args()
    dry = a.dry_run is not None
    sources = qvh_sources()
    runs = {
        (ds, arm): load(ds, arm, dry)
        for ds in ("qvh", "chapters")
        for arm in ("a", "s", "p2")
    }
    out: dict = {"families": {}, "descriptive": {}}
    for fam, tests in FAMILIES.items():
        rows = []
        for ds, x, y, m in tests:
            X, Y = runs[(ds, x)], runs[(ds, y)]
            keys = sorted(set(X) & set(Y))
            diffs = [X[k][m] - Y[k][m] for k in keys]
            cl = [cluster_of(Y[k], sources) for k in keys]
            mean, lo, hi, p = cluster_bootstrap_test(diffs, cl)
            rows.append({
                "dataset": ds, "comparison": f"{x} - {y}", "metric": m, "n": len(keys),
                "clusters": len(set(cl)), "mean_x": float(np.mean([X[k][m] for k in keys])),
                "mean_y": float(np.mean([Y[k][m] for k in keys])), "delta": mean, "ci95": [lo, hi], "p": p,
            })  # fmt: skip
        for r, ph in zip(rows, holm([r["p"] for r in rows]), strict=True):
            r["p_holm"] = ph
        out["families"][fam] = rows
    for (ds, arm), Q in runs.items():
        qs = list(Q.values())
        lat = [q["latency_ms"] for q in qs]
        out["descriptive"][f"{ds}_{arm}"] = {
            "n": len(qs),
            **{
                m: float(np.mean([q[m] for q in qs])) for m in DESCRIPTIVE if m in qs[0]
            },
            "latency_p50_ms": float(np.percentile(lat, 50)),
            "latency_p95_ms": float(np.percentile(lat, 95)),
            "localize_p50_ms": float(
                np.median([q["timings_ms"].get("localize", 0) for q in qs])
            ),
        }
    prim = out["families"]["primary"]
    out["success"] = all(r["delta"] > 0 and r["p_holm"] < 0.05 for r in prim)
    out["costs"] = [
        r
        for f in out["families"].values()
        for r in f
        if r["delta"] < 0 and r["p_holm"] < 0.05
    ]
    out_path = Path(a.dry_run) if dry else OUT
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2))
    for fam, rows in out["families"].items():
        print(fam)
        for r in rows:
            print(
                f"  {r['dataset']:8} {r['comparison']} {r['metric']:7} {r['mean_y']:.3f} -> {r['mean_x']:.3f} "
                f"Δ {r['delta']:+.3f} [{r['ci95'][0]:+.3f},{r['ci95'][1]:+.3f}] p_holm={r['p_holm']:.4f} "
                f"n={r['n']} clusters={r['clusters']}"
            )
    print("success:", out["success"], "| costs:", len(out["costs"]))
    for k, v in out["descriptive"].items():
        print(
            f"  {k:12}",
            " ".join(f"{m}={x:.3f}" for m, x in v.items() if m != "n"),
            f"n={v['n']}",
        )


if __name__ == "__main__":
    main()
