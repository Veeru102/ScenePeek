"""Offline localisation evaluation (video scope): the Phase 1 peak-span rule on raw SigLIP
similarity vs learned temporal models, on identical inputs, with paired bootstrap + Holm.

    backend/.venv/bin/python scripts/phase2_eval_local.py OUT_NAME SPEC [SPEC ...] --models v1 [v2 ...]
Specs must be dev or train (role checked). Writes eval/results/phase2/local_<OUT_NAME>.json.
"""

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np
import phase2_data as data
from scenepeek.eval.metrics import Range, center_metrics, mean_ap, recall_at_iou
from scenepeek.eval.report import holm, paired_bootstrap_test
from scenepeek.search import evidence, localize, tempo

METRICS = ("r1@0.5", "r1@0.7", "map", "c@1")


def score(e: dict, spans) -> dict:
    hits = [Range(e["video"], s.start_s, s.end_s) for s in spans]
    rel = [Range(e["video"], a, b) for a, b in e["gt"]]
    return {"r1@0.5": recall_at_iou(hits, rel, 1, 0.5), "r1@0.7": recall_at_iou(hits, rel, 1, 0.7),
            "map": mean_ap(hits, rel), "c@1": center_metrics(hits, rel)["c@1"]}  # fmt: skip


def run_model(m: tempo.Tempo, e: dict) -> np.ndarray:
    F = e["F"].astype(np.float32)
    vis = F @ e["q_sig"]
    proj = F @ m.proj_vectors(e["q_sig"]).T
    seg = (evidence.segment_curves(e["ts"], e["segs"], e["text"], e["q_bge"]) if e["segs"] else
           {"curves": {c: np.zeros_like(vis) for c in ("text", "lexical", "ocr")},
            "masks": {"text": 0.0, "lexical": 0.0, "ocr": 0.0}})  # fmt: skip
    return m.curve(vis, proj, seg, e["q_sig"], e["q_bge"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("specs", nargs="+")
    ap.add_argument("--models", nargs="*", default=[])
    a = ap.parse_args()
    exs = [e for s in a.specs for e in data.library(s)]
    per: dict[str, dict[str, dict]] = {
        "peak-span (phase 1)": {},
        "whole video": {},
        "random span": {},
    }
    rng = random.Random(0)
    models = {v: tempo.Tempo.load(v) for v in a.models}
    for v in a.models:
        per[f"tempo:{v}"] = {}
    for e in exs:
        key = f"{e['dataset']}:{e['qid']}"
        F = e["F"].astype(np.float32)
        ts = e["ts"]
        per["peak-span (phase 1)"][key] = score(
            e,
            localize.localize(ts, {"visual": F @ e["q_sig"]}, {"visual": 1.0}, 0.5, 10),
        )
        whole = [localize.Span(float(ts[0]), float(ts[-1]) + 1, 0.0)]
        per["whole video"][key] = score(e, whole)
        L = float(np.median([b - a for x in exs for a, b in x["gt"]]))
        st = rng.uniform(float(ts[0]), max(float(ts[0]), float(ts[-1]) + 1 - L))
        per["random span"][key] = score(e, [localize.Span(st, st + L, 0.0)])
        for v, m in models.items():
            per[f"tempo:{v}"][key] = score(
                e,
                localize.localize(
                    ts, {"m": run_model(m, e)}, {"m": 1.0}, m.meta["delta"], 10
                ),
            )
    keys = sorted(per["peak-span (phase 1)"])
    out = {
        "specs": a.specs,
        "n": len(keys),
        "overall": {},
        "tests": [],
        "per_query": per,
    }
    for name, rows in per.items():
        out["overall"][name] = {
            m: float(np.mean([rows[k][m] for k in keys])) for m in METRICS
        }
    base = per["peak-span (phase 1)"]
    for v in a.models:
        for m in METRICS:
            mean, lo, hi, p = paired_bootstrap_test(
                [per[f"tempo:{v}"][k][m] - base[k][m] for k in keys]
            )
            out["tests"].append(
                {"model": v, "metric": m, "delta": mean, "ci95": [lo, hi], "p": p}
            )
    for t, ph in zip(out["tests"], holm([t["p"] for t in out["tests"]]), strict=True):
        t["p_holm"] = ph
    dest = ROOT / f"eval/results/phase2/local_{a.name}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=1))
    print(f"n={out['n']}")
    for name, o in out["overall"].items():
        print(f"  {name:<28} " + " ".join(f"{m}={o[m]:.3f}" for m in METRICS))
    for t in out["tests"]:
        print(
            f"  Δ {t['model']} {t['metric']:<7} {t['delta']:+.3f} [{t['ci95'][0]:+.3f},{t['ci95'][1]:+.3f}] p_holm={t['p_holm']:.4f}"
        )


if __name__ == "__main__":
    main()
