"""Pre-registration 2 (eval/PROTOCOL.md): the Phase 1 search configuration vs the Phase 0 one, end
to end, for held-out QVHighlights queries over a ~480-video library. This file is the analysis
exactly as pre-registered; it is committed before either arm runs and must not change afterwards.

    backend/.venv/bin/python scripts/heldout_prereg2.py ARM_A.json ARM_B.json [--dev]
--dev runs the identical analysis on dev artifacts (a dry run of the code path, no claims).
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from scenepeek.eval.report import holm, paired_bootstrap_test

METRICS = ("r1@0.5", "map", "mrr")  # primary first
ALPHA = 0.05
DESCRIPTIVE = ("r1@0.7", "hit@1", "hit@10")


def main(a_path: str, b_path: str, dev: bool) -> dict:
    ra, rb = (json.loads(Path(p).read_text()) for p in (a_path, b_path))
    a = {q["id"]: q for q in ra["queries"]}
    b = {q["id"]: q for q in rb["queries"]}
    common = sorted(set(a) & set(b))
    tests = []
    for m in METRICS:
        mean, lo, hi, p = paired_bootstrap_test([b[q][m] - a[q][m] for q in common])
        tests.append(
            {
                "metric": m,
                "a": _mean(a, common, m),
                "b": _mean(b, common, m),
                "delta": mean,
                "ci95": [lo, hi],
                "p": p,
            }
        )
    for t, pa in zip(tests, holm([t["p"] for t in tests]), strict=True):
        t["p_holm"] = pa
    primary = tests[0]
    result = {
        "prereg": 2,
        "dry_run_on_dev": dev,
        "reports": [a_path, b_path],
        "git": [r["provenance"]["git"].get("short") for r in (ra, rb)],
        "n_paired": len(common),
        "unpaired": sorted(set(a) ^ set(b)),
        "tests": tests,
        "success": primary["delta"] > 0 and primary["p_holm"] < ALPHA,
        "descriptive": {
            "metrics": {
                m: {"a": _mean(a, common, m), "b": _mean(b, common, m)}
                for m in DESCRIPTIVE
            },
            "latency_p50_ms": {
                "a": ra["overall"]["latency_p50_ms"],
                "b": rb["overall"]["latency_p50_ms"],
            },
            "latency_p95_ms": {
                "a": ra["overall"]["latency_p95_ms"],
                "b": rb["overall"]["latency_p95_ms"],
            },
        },
    }
    print(json.dumps({k: v for k, v in result.items() if k != "unpaired"}, indent=1))
    if not dev:
        dest = ROOT / "eval/results/heldout/prereg2_result.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(result, indent=1))
    return result


def _mean(rows: dict, keys: list[str], m: str) -> float:
    return sum(rows[k][m] for k in keys) / max(1, len(keys))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], "--dev" in sys.argv)
