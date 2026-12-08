"""Phase 0: separate the metric change from the code changes.

Rescores the stored top-10 hits of existing reports with both AP definitions: v1 (pre-2026-12,
non-interpolated) and v2 (official QVHighlights). The ranking stays fixed, so the before/after
difference in any one report is due to the metric alone.

    backend/.venv/bin/python scripts/phase0_rescore.py SPEC.yaml REPORT.json [REPORT.json ...]
"""

import json
import subprocess
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from scenepeek.eval import experiment as ex
from scenepeek.eval import metrics as v2

v1 = types.ModuleType("metrics_v1")
sys.modules["metrics_v1"] = (
    v1  # v1 functions only read .start_s/.end_s, so v2 Ranges work
)
exec(  # noqa: S102 - trusted: our own file at a fixed commit
    subprocess.run(
        ["git", "show", "dd4dbbb^:backend/scenepeek/eval/metrics.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout,
    v1.__dict__,
)


def main(spec_path: str, reports: list[str]) -> None:
    spec = ex.ExperimentSpec.from_yaml(spec_path)
    with ex._sync_session() as s:
        qs, _, _ = ex.load_queries(s, spec)
    gt = {q.key: q.relevant for q in qs}
    out = {}
    for path in reports:
        r = json.loads(Path(path).read_text())
        rows = [q for q in r["queries"] if q["id"] in gt]
        acc = {
            "v1_map": 0.0,
            "v2_map": 0.0,
            "v1_map@0.5": 0.0,
            "v2_map@0.5": 0.0,
            "r1@0.5": 0.0,
            "r1@0.7": 0.0,
        }
        for q in rows:
            hits = [
                v2.Range(h["video"], h["start_s"], h["end_s"])
                for h in q["hits"][: spec.limit]
            ]
            g = gt[q["id"]]
            acc["v1_map"] += v1.mean_ap(hits, g)
            acc["v2_map"] += v2.mean_ap(hits, g)
            acc["v1_map@0.5"] += v1.average_precision_at_iou(hits, g, 0.5)
            acc["v2_map@0.5"] += v2.average_precision_at_iou(hits, g, 0.5)
            acc["r1@0.5"] += v2.recall_at_iou(hits, g, 1, 0.5)
            acc["r1@0.7"] += v2.recall_at_iou(hits, g, 1, 0.7)
        n = len(rows) or 1
        out[Path(path).name] = {
            "n": len(rows),
            **{k: round(v / n, 4) for k, v in acc.items()},
        }
        print(Path(path).name, out[Path(path).name])
    dest = ROOT / "eval/results/phase0/rescore.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    prev = json.loads(dest.read_text()) if dest.exists() else {}
    dest.write_text(json.dumps({**prev, **out}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
