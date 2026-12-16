"""Span extent on the pre-registration 3 held-out reports (descriptive, after unsealing).

Given the top hit is in a right video: is its centre inside a ground-truth span, its IoU >= 0.5,
and how long is it against the ground truth? Run from backend/:
    .venv/bin/python ../scripts/phase2_span_extent.py
Writes eval/results/heldout/prereg3_span_extent.json.
"""

import json
import statistics

from scenepeek.eval import experiment as ex
from scenepeek.eval.metrics import Range, iou

out = {}
for ds in ("qvh", "chapters"):
    spec = ex.ExperimentSpec.from_yaml(
        f"../eval/experiments/phase2/heldout/{ds}_a.yaml"
    )
    with ex._sync_session() as s:
        qs, _, _ = ex.load_queries(s, spec)
    gt = {q.key: q.relevant for q in qs}
    for arm in ("a", "s", "p2"):
        with open(f"../eval/results/heldout/p2_heldout_{ds}_{arm}.json") as f:
            r = json.load(f)
        cen, io, pl, gl = [], [], [], []
        for q in r["queries"]:
            g = gt.get(q["id"])
            if not g or not q["hits"]:
                continue
            h = q["hits"][0]
            hr = Range(h["video"], h["start_s"], h["end_s"])
            gv = [x for x in g if x.video == hr.video]
            if not gv:
                continue
            best = max(gv, key=lambda x: iou(hr, x))
            c = (hr.start_s + hr.end_s) / 2
            cen.append(any(x.start_s <= c <= x.end_s for x in gv))
            io.append(iou(hr, best) >= 0.5)
            pl.append(hr.end_s - hr.start_s)
            gl.append(best.end_s - best.start_s)
        row = {
            "n_video@1": len(cen),
            "centre_in_gt|video@1": sum(cen) / len(cen),
            "r1@0.5|video@1": sum(io) / len(io),
            "pred_len_p50_s": statistics.median(pl),
            "gt_len_p50_s": statistics.median(gl),
        }
        out[f"{ds}_{arm}"] = row
        print(ds, arm, {k: round(v, 3) for k, v in row.items()})
with open("../eval/results/heldout/prereg3_span_extent.json", "w") as f:
    json.dump(out, f, indent=2)
