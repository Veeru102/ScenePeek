"""Where does end-to-end retrieval fail: finding the video, or localising inside it?

For each report (same spec family, same queries), decomposes top-1 accuracy into
    video@k              a top-k hit is in a ground-truth video
    R1@0.5 | video@1     the top hit is in the right video AND overlaps GT at IoU >= 0.5
and summarises per-stage latency (p50 of report rows' timings_ms).

    backend/.venv/bin/python scripts/phase1_bottlenecks.py SPEC.yaml REPORT.json [REPORT.json ...]
"""

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from scenepeek.eval import experiment as ex
from scenepeek.eval.metrics import Range, iou


def video_rank(hits: list[Range], gt_videos: set[str]) -> int | None:
    seen: list[str] = []
    for h in hits:
        if h.video not in seen:
            seen.append(h.video)
        if h.video in gt_videos:
            return seen.index(h.video) + 1
    return None


def analyse(report: dict, gt: dict[str, list[Range]]) -> dict:
    rows = [q for q in report["queries"] if q["id"] in gt]
    out = {"n": len(rows)}
    vr, r5_given, stage = [], [], {}
    for q in rows:
        hits = [Range(h["video"], h["start_s"], h["end_s"]) for h in q["hits"][:10]]
        g = gt[q["id"]]
        vr.append(video_rank(hits, {x.video for x in g}))
        if hits and hits[0].video in {x.video for x in g}:
            r5_given.append(max(iou(hits[0], x) for x in g) >= 0.5)
        for k, v in (q.get("timings_ms") or {}).items():
            stage.setdefault(k, []).append(v)
    for k in (1, 5, 10):
        out[f"video@{k}"] = sum(1 for r in vr if r is not None and r <= k) / max(
            1, len(vr)
        )
    out["r1@0.5"] = report["overall"].get("r1@0.5")
    out["r1@0.7"] = report["overall"].get("r1@0.7")
    out["map"] = report["overall"].get("map")
    out["r1@0.5|video@1"] = sum(r5_given) / max(1, len(r5_given))
    out["latency_p50_ms"] = report["overall"].get("latency_p50_ms")
    out["stage_p50_ms"] = {
        k: round(statistics.median(v), 1) for k, v in sorted(stage.items())
    }
    return out


def main(spec_path: str, reports: list[str]) -> None:
    spec = ex.ExperimentSpec.from_yaml(spec_path)
    with ex._sync_session() as s:
        qs, _, _ = ex.load_queries(s, spec)
    gt = {q.key: q.relevant for q in qs}
    res = {}
    for p in reports:
        r = json.loads(Path(p).read_text())
        res[r["name"]] = analyse(r, gt)
    cols = (
        "n",
        "video@1",
        "video@5",
        "video@10",
        "r1@0.5|video@1",
        "r1@0.5",
        "r1@0.7",
        "map",
        "latency_p50_ms",
    )
    print("| report | " + " | ".join(cols) + " |")
    print("|---|" + "---|" * len(cols))
    for name, a in res.items():
        cells = [f"{a[c]:.3f}" if isinstance(a[c], float) else str(a[c]) for c in cols]
        print(f"| {name} | " + " | ".join(cells) + " |")
    for name, a in res.items():
        print(f"{name}: stage p50 ms {a['stage_p50_ms']}")
    dest = ROOT / f"eval/results/phase1/bottlenecks_{spec.name}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
