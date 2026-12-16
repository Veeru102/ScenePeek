"""Offline video-ranking evaluation on corpus-scope ranking data (scripts/phase2_rank_data.py).

Rankers re-order each query's candidate videos; metrics are video@1/5/10 and video MRR over all
queries (a ground-truth video outside the candidates counts as a miss for every ranker).

    backend/.venv/bin/python scripts/phase2_rank_eval.py OUT SPEC_NAME --tempo VERSION [--vscore VERSION]
"""

import argparse
import json
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import numpy as np
from scenepeek.eval.report import holm, paired_bootstrap_test
from scenepeek.search import evidence, tempo, vscore

RANK = ROOT / "data/features/rank"


def cand_features(d: dict, model: tempo.Tempo) -> dict[str, np.ndarray]:
    """qid -> (n_candidates, len(vscore.NAMES)) raw features (NaN row: no evidence for the video)."""
    out = {}
    for q in d["queries"]:
        rows = []
        for v in q["cands"]:
            e = d["videos"].get(v)
            rk = vscore.ranks(q["rank_default"].get(v), q["rank_dense"].get(v))
            if e is None or not len(e["ts"]):
                rows.append(
                    np.concatenate(
                        [np.full(len(vscore.EVIDENCE), np.nan, dtype=np.float32), rk]
                    )
                )
                continue
            F = e["F"].astype(np.float32)
            vis = F @ q["q_sig"]
            seg = evidence.segment_curves(e["ts"], e["segs"], q["text"], q["q_bge"])
            logit = model.curve(
                vis, F @ model.proj_vectors(q["q_sig"]).T, seg, q["q_sig"], q["q_bge"]
            )
            rows.append(np.concatenate([vscore.evidence(vis, logit, seg), rk]))
        out[q["qid"]] = np.stack(rows)
    return out


def metrics(order: list[str], gt: list[str]) -> dict:
    r = next((i for i, v in enumerate(order, 1) if v in gt), None)
    return {"v@1": float(r == 1), "v@5": float(bool(r) and r <= 5), "v@10": float(bool(r) and r <= 10),
            "vmrr": 1.0 / r if r else 0.0}  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("data")
    ap.add_argument("--tempo", required=True)
    ap.add_argument("--vscore", nargs="*", default=[])
    a = ap.parse_args()
    d = pickle.loads((RANK / f"{a.data}.pkl").read_bytes())
    feats = cand_features(d, tempo.Tempo.load(a.tempo))
    rankers = {
        "default (phase 1)": lambda q, X: sorted(
            q["rank_default"], key=q["rank_default"].get
        ),
        "dense lane": lambda q, X: sorted(q["rank_dense"], key=q["rank_dense"].get),
    }
    for f in ("vis_max", "vis_top5", "tempo_max", "tempo_top5"):
        j = vscore.NAMES.index(f)
        rankers[f] = lambda q, X, j=j: [
            q["cands"][i] for i in np.argsort(-np.nan_to_num(X[:, j], nan=-1e9))
        ]
    for v in a.vscore:
        m = vscore.load(v)
        rankers[f"vscore:{v}"] = lambda q, X, m=m: [
            q["cands"][i] for i in np.argsort(-m.score(X))
        ]
    per = {
        name: {q["qid"]: metrics(fn(q, feats[q["qid"]]), q["gt"]) for q in d["queries"]}
        for name, fn in rankers.items()
    }
    keys = sorted(per["default (phase 1)"])
    out = {
        "data": a.data,
        "tempo": a.tempo,
        "n": len(keys),
        "overall": {},
        "tests": [],
        "per_query": per,
    }
    for name, rows in per.items():
        out["overall"][name] = {
            m: float(np.mean([rows[k][m] for k in keys]))
            for m in ("v@1", "v@5", "v@10", "vmrr")
        }
    for name in per:
        if name.startswith(("vscore", "tempo")):
            for m in ("v@1", "vmrr"):
                mean, lo, hi, p = paired_bootstrap_test(
                    [per[name][k][m] - per["default (phase 1)"][k][m] for k in keys]
                )
                out["tests"].append(
                    {
                        "ranker": name,
                        "metric": m,
                        "delta": mean,
                        "ci95": [lo, hi],
                        "p": p,
                    }
                )
    for t, ph in zip(out["tests"], holm([t["p"] for t in out["tests"]]), strict=True):
        t["p_holm"] = ph
    dest = ROOT / f"eval/results/phase2/rank_{a.out}.json"
    dest.write_text(json.dumps(out, indent=1))
    print(f"n={out['n']}")
    for name, o in out["overall"].items():
        print(f"  {name:<22} " + " ".join(f"{m}={x:.3f}" for m, x in o.items()))
    for t in out["tests"]:
        print(
            f"  Δ {t['ranker']} {t['metric']} {t['delta']:+.3f} [{t['ci95'][0]:+.3f},{t['ci95'][1]:+.3f}] p_holm={t['p_holm']:.4f}"
        )


if __name__ == "__main__":
    main()
