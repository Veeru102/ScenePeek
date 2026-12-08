"""Controls for phase1_dense_siglip.py: is the gain query-conditioned or a length/saliency prior?

Same cached per-second embeddings and extractors, with (a) the true query, (b) the query of a
different clip (fixed derangement), (c) Gaussian random scores (20 seeds).
    backend/.venv/bin/python scripts/phase1_dense_siglip_controls.py
"""

import json
import random
import statistics
import sys
from pathlib import Path

import numpy as np

ROOT = Path("/Users/veerusenthil/code/ScenePeek")
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "backend"))
import phase1_dense_siglip as P
from scenepeek.core.config import get_settings
from scenepeek.eval.metrics import Range
from scenepeek.ml import siglip

cache = get_settings().cache_dir / "phase1_siglip"
dev = set((ROOT / "eval/subsets/qvh_val_150.txt").read_text().split())
rows = [
    json.loads(x)
    for x in (ROOT / "data/qvhighlights/highlight_val_release.jsonl")
    .read_text()
    .splitlines()
]
rows = [r for r in rows if r["vid"] in dev and (cache / f"{r['vid']}.npy").exists()]
print(len(rows))
emb = {r["vid"]: np.load(cache / f"{r['vid']}.npy").astype(np.float32) for r in rows}
qe = {r["qid"]: siglip.embed_text(r["query"]) for r in rows}


def run(make_sim, methods):
    acc = {m: [] for m in methods}
    for i, r in enumerate(rows):
        sim = make_sim(i, r)
        gt = [Range("c", a, b) for a, b in r["relevant_windows"]]
        for m in methods:
            if m == "fixed20@75/mean":
                ranked = P.nms(
                    [
                        (P.score(sim, a, b, "mean"), a, b)
                        for a, b in P.windows(len(sim), P.LAYOUTS["fixed20@75"])
                    ]
                )
            else:
                ranked = P.peak_spans(sim, float(m.split("=")[1]))
            acc[m].append(P._metrics(ranked, gt))
    return {
        m: {
            k: round(statistics.mean(x[k] for x in v), 3)
            for k in ("r1@0.5", "r1@0.7", "map", "mean_len")
        }
        for m, v in acc.items()
    }


M = ["fixed20@75/mean", "peak-span/d=0.5", "peak-span/d=0.75"]
out = {"n": len(rows), "true_query": run(lambda i, r: emb[r["vid"]] @ qe[r["qid"]], M)}
# wrong query: the query of another clip (fixed derangement)
rng = random.Random(0)
perm = list(range(len(rows)))
while any(p == i or rows[p]["vid"] == rows[i]["vid"] for i, p in enumerate(perm)):
    rng.shuffle(perm)
out["wrong_query"] = run(lambda i, r: emb[r["vid"]] @ qe[rows[perm[i]]["qid"]], M)
# random scores (smooth-ish noise, averaged over 20 seeds)
res = []
for seed in range(20):
    g = np.random.default_rng(seed)
    res.append(
        run(lambda i, r, g=g: g.normal(size=len(emb[r["vid"]])).astype(np.float32), M)
    )
out["random_scores"] = {
    m: {k: round(statistics.mean(x[m][k] for x in res), 3) for k in res[0][m]}
    for m in M
}
print(json.dumps(out, indent=1))
(ROOT / "eval/results/phase1/dense_siglip_controls.json").write_text(
    json.dumps(out, indent=1)
)
