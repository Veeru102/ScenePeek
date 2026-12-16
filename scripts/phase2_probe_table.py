"""Print overall and per-modality metrics of online probe reports side by side.

backend/.venv/bin/python scripts/phase2_probe_table.py eval/results/phase2/online/<a>.json [...]
"""

import json
import sys

COLS = ("hit@1", "mrr", "r1@0.5", "map", "video@1", "c@1", "latency_p50_ms")


def row(name: str, m: dict) -> str:
    return (
        f"{name:34}"
        + "".join(
            f" {c}={m[c]:.3f}" if isinstance(m.get(c), float) else "" for c in COLS
        )
        + f" n={m.get('n', '')}"
    )


for path in sys.argv[1:]:
    with open(path) as f:
        d = json.load(f)
    print(row(d["name"], d["overall"]))
    for mod, m in sorted((d.get("by_modality") or {}).items()):
        print(row(f"   {mod}", m))
