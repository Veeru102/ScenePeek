"""Pre-registration 1 (eval/PROTOCOL.md): dense per-second SigLIP peak-span vs the system default on
the sealed QVHighlights held-out clips. This file is the analysis exactly as pre-registered; it is
committed before the held-out clips are fetched and must not change afterwards.

    backend/.venv/bin/python scripts/heldout_prereg1.py SYSTEM_REPORT.json DENSE.json [--dev]
--dev runs the identical analysis on the dev artifacts (a dry run of the code path, no claims).
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from scenepeek.eval.report import holm, paired_bootstrap_test

ARM_B = "peak-span/d=0.5"
METRICS = ("map", "r1@0.5", "r1@0.7")  # primary first
ALPHA = 0.05
DESCRIPTIVE = (
    "fixed20@75/mean",
    "peak-span/d=0.25",
    "peak-span/d=0.75",
    "fixed10/mean",
)


def main(system_path: str, dense_path: str, dev: bool) -> dict:
    system = json.loads(Path(system_path).read_text())
    dense = json.loads(Path(dense_path).read_text())
    a = {q["id"]: q for q in system["queries"]}
    b = dense["per_query"][ARM_B]
    common = sorted(set(a) & set(b))
    only = {
        "system_only": sorted(set(a) - set(b)),
        "dense_only": sorted(set(b) - set(a)),
    }
    tests = []
    for m in METRICS:
        d = [b[q][m] - a[q][m] for q in common]
        mean, lo, hi, p = paired_bootstrap_test(d)
        tests.append(
            {
                "metric": m,
                "system": _mean(a, common, m),
                "dense": _mean(b, common, m),
                "delta": mean,
                "ci95": [lo, hi],
                "p": p,
            }
        )
    for t, pa in zip(tests, holm([t["p"] for t in tests]), strict=True):
        t["p_holm"] = pa
    primary = tests[0]
    result = {
        "prereg": 1,
        "dry_run_on_dev": dev,
        "system_report": system_path,
        "dense_report": dense_path,
        "system_git": system.get("provenance", {}).get("git", {}).get("short"),
        "dense_git": dense.get("git", {}).get("short"),
        "n_paired": len(common),
        "unpaired": only,
        "tests": tests,
        "success": primary["delta"] > 0 and primary["p_holm"] < ALPHA,
        "descriptive": {
            m: {k: _mean(dense["per_query"][m], common, k) for k in METRICS}
            for m in DESCRIPTIVE
            if m in dense["per_query"]
        },
    }
    print(json.dumps({k: v for k, v in result.items() if k != "unpaired"}, indent=1))
    if not dev:
        dest = ROOT / "eval/results/heldout/prereg1_result.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(result, indent=1))
    return result


def _mean(rows: dict, keys: list[str], m: str) -> float:
    return sum(rows[k][m] for k in keys) / max(1, len(keys))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], "--dev" in sys.argv)
