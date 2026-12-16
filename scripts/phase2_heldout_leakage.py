"""Post-hoc (not pre-registered): re-score pre-registrations 1 and 2 on the held-out queries whose
source YouTube video has no clip in the dev subset. 31 of the 150 held-out clips share a source
video with dev (the subsets were drawn per clip). Uses only committed per-query results.

    backend/.venv/bin/python scripts/phase2_heldout_leakage.py -> eval/results/heldout/leakage_reanalysis.json
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from scenepeek.eval.report import paired_bootstrap_test  # noqa: E402


def yt(clip: str) -> str:
    return clip.rsplit("_", 2)[0]


def main() -> None:
    dev = {yt(x.strip()) for x in open(ROOT / "eval/subsets/qvh_val_150.txt") if x.strip()}
    val = [json.loads(x) for x in open(ROOT / "data/qvhighlights/highlight_val_release.jsonl")]
    leaked = {str(r["qid"]) for r in val if yt(r["vid"]) in dev}
    H = ROOT / "eval/results/heldout"
    out = {"leaked_source_videos": len(dev), "note": "post hoc; descriptive"}
    sysr = {q["id"]: q for q in json.loads((H / "qvh_val_heldout.json").read_text())["queries"]}
    dense = json.loads((H / "dense_siglip_heldout.json").read_text())["per_query"]["peak-span/d=0.5"]
    a = {q["id"]: q for q in json.loads((H / "prereg2_a.json").read_text())["queries"]}
    b = {q["id"]: q for q in json.loads((H / "prereg2_b.json").read_text())["queries"]}
    for name, (x, y, metrics) in {
        "prereg1": (sysr, dense, ("map", "r1@0.5", "r1@0.7")),
        "prereg2": (a, b, ("r1@0.5", "map", "mrr")),
    }.items():
        common = sorted(set(x) & set(y))
        res = {}
        for part, keys in (
            ("all", common),
            ("clean", [k for k in common if k not in leaked]),
            ("leaked", [k for k in common if k in leaked]),
        ):
            row = {"n": len(keys)}
            for m in metrics:
                d = [y[k][m] - x[k][m] for k in keys]
                mean, lo, hi, p = paired_bootstrap_test(d)
                row[m] = {
                    "a": sum(x[k][m] for k in keys) / len(keys),
                    "b": sum(y[k][m] for k in keys) / len(keys),
                    "delta": mean,
                    "ci95": [lo, hi],
                    "p": p,
                }
            res[part] = row
        out[name] = res
    (H / "leakage_reanalysis.json").write_text(json.dumps(out, indent=1))
    for name in ("prereg1", "prereg2"):
        for part, row in out[name].items():
            cells = " ".join(
                f"{m} {v['a']:.3f}->{v['b']:.3f} ({v['delta']:+.3f} [{v['ci95'][0]:+.3f},{v['ci95'][1]:+.3f}])"
                for m, v in row.items()
                if m != "n"
            )
            print(f"{name} {part:<6} n={row['n']:<3} {cells}")


if __name__ == "__main__":
    main()
