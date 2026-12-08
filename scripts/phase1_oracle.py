"""Phase 1 feasibility, part 1: what does the retrieval unit allow? (annotations only, no models)

For a candidate index layout (fixed windows of w seconds at a stride, or a multi-scale union),
the *oracle* picks the best window per query: its R1@IoU / mAP is the ceiling of any ranking over
that layout. Comparing ceilings with the index cost (windows per clip) says whether denser or
multi-resolution units are worth building before any model is involved.

Uses QVHighlights train (fit/analysis split) and the dev val-150; never the sealed held-out clips.
    python scripts/phase1_oracle.py  ->  eval/results/phase1/oracle.json + oracle.md
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from scenepeek.eval.metrics import Range, mean_ap, recall_at_iou

CLIP = 150.0


def grid(w: float, stride: float) -> list[tuple[float, float]]:
    out, a = [], 0.0
    while a + w <= CLIP + 1e-9:
        out.append((a, a + w))
        a += stride
    if not out or out[-1][1] < CLIP - 1e-9:  # cover the tail
        out.append((max(0.0, CLIP - w), CLIP))
    return out


def layouts() -> dict[str, list[tuple[float, float]]]:
    L = {}
    for w in (2, 4, 6, 8, 10, 15, 20, 30, 45, 60):
        for ov in (0.0, 0.5, 0.75):
            L[f"fixed w={w}s overlap={int(ov * 100)}%"] = grid(w, w * (1 - ov))
    L["system-like: speech-snapped 6-15s (approx. 10s grid)"] = grid(10, 10)
    for scales in (
        (4, 8, 16, 32),
        (2, 4, 8, 16, 32, 64),
        (6, 12, 24, 48),
        (10, 20, 40),
    ):
        L[f"multi-scale {scales} overlap=50%"] = [
            x for w in scales for x in grid(w, w / 2)
        ]
    L["all 2s-aligned spans (perfect-boundary ceiling)"] = [
        (a * 2.0, b * 2.0) for a in range(75) for b in range(a + 1, 76)
    ]
    return L


def oracle(rows, wins) -> dict:
    r5 = r7 = mp = 0.0
    for r in rows:
        gt = [Range("c", a, b) for a, b in r["relevant_windows"]]
        cands = [Range("c", a, b) for a, b in wins]
        ranked = sorted(cands, key=lambda c: max(_iou(c, g) for g in gt), reverse=True)[
            :10
        ]
        r5 += recall_at_iou(ranked, gt, 1, 0.5)
        r7 += recall_at_iou(ranked, gt, 1, 0.7)
        mp += mean_ap(ranked, gt)
    n = len(rows)
    return {
        "r1@0.5": r5 / n,
        "r1@0.7": r7 / n,
        "map": mp / n,
        "windows_per_clip": len(wins),
    }


def _iou(a: Range, b: Range) -> float:
    inter = max(0.0, min(a.end_s, b.end_s) - max(a.start_s, b.start_s))
    return inter / ((a.end_s - a.start_s) + (b.end_s - b.start_s) - inter)


def main() -> None:
    qvh = ROOT / "data" / "qvhighlights"
    dev_ids = set((ROOT / "eval/subsets/qvh_val_150.txt").read_text().split())
    held = set((ROOT / "eval/subsets/qvh_val_heldout_150.txt").read_text().split())
    val = [
        json.loads(x)
        for x in (qvh / "highlight_val_release.jsonl").read_text().splitlines()
    ]
    train = [
        json.loads(x)
        for x in (qvh / "highlight_train_release.jsonl").read_text().splitlines()
    ]
    sets = {"dev150": [r for r in val if r["vid"] in dev_ids], "train": train}
    assert not any(r["vid"] in held for r in sets["dev150"])
    out = {
        "note": "oracle = best window per query (ceiling of any ranking over the layout)",
        "sets": {},
    }
    for name, rows in sets.items():
        res = {lay: oracle(rows, wins) for lay, wins in layouts().items()}
        out["sets"][name] = {"n": len(rows), "layouts": res}
        print(f"\n## {name} (n={len(rows)})")
        for lay, m in res.items():
            print(
                f"{lay:<55} R1@.5 {m['r1@0.5']:.3f}  R1@.7 {m['r1@0.7']:.3f}  mAP {m['map']:.3f}  "
                f"windows/clip {m['windows_per_clip']}"
            )
    dest = ROOT / "eval/results/phase1"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "oracle.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
