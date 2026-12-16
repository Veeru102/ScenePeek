"""Which evidence channels the temporal model relies on, per dataset (video scope): drop the
transcript-embedding, lexical or OCR channel (curve zeroed, mask 0) at inference and re-score.

    backend/.venv/bin/python scripts/phase2_channel_ablation.py OUT_NAME MODEL SPEC [SPEC ...]
Writes eval/results/phase2/ablation_<OUT_NAME>.json.
"""

import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np
import phase2_data as data
import phase2_eval_local as local
from scenepeek.search import evidence, localize, tempo

VARIANTS = {
    "all": (),
    "-text": ("text",),
    "-lexical": ("lexical",),
    "-ocr": ("ocr",),
    "visual only": ("text", "lexical", "ocr"),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("model")
    ap.add_argument("specs", nargs="+")
    a = ap.parse_args()
    m = tempo.Tempo.load(a.model)
    orig = evidence.segment_curves
    out: dict = {"model": a.model, "specs": a.specs, "results": {}}
    for spec in a.specs:
        exs = data.library(spec)
        res = {}
        for name, drop in VARIANTS.items():

            def curves(ts, segs, q, qb, drop=drop):
                r = orig(ts, segs, q, qb)
                for c in drop:
                    r["curves"][c] = np.zeros_like(r["curves"][c])
                    r["masks"][c] = 0.0
                return r

            evidence.segment_curves = curves
            by = collections.defaultdict(list)
            for e in exs:
                sp = localize.localize(
                    e["ts"],
                    {"m": local.run_model(m, e)},
                    {"m": 1.0},
                    m.meta["delta"],
                    10,
                )
                r = local.score(e, sp)
                by["all"].append(r)
                if e.get("modality") not in (None, "", "all"):
                    by[e["modality"]].append(r)
            evidence.segment_curves = orig
            res[name] = {
                g: {k: float(np.mean([r[k] for r in rows])) for k in local.METRICS}
                | {"n": len(rows)}
                for g, rows in by.items()
            }
            print(
                spec,
                f"{name:12}",
                " ".join(f"{k}={v:.3f}" for k, v in res[name]["all"].items()),
            )
        out["results"][spec] = res
    path = ROOT / f"eval/results/phase2/ablation_{a.name}.json"
    path.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
