"""Render the Phase 6 fixed-arrival comparison as a dependency-free SVG."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "eval/results/phase6"


def cases(name):
    return [
        r
        for r in json.loads((RESULTS / f"search_{name}_open.json").read_text())["runs"]
        if r["offered_rps"] == 15
    ]


def main():
    arms = [
        ("Unlimited", cases("before"), "#68799a"),
        ("Six admitted", cases("after"), "#30bbaa"),
    ]
    content = []
    for i, (label, runs, color) in enumerate(arms):
        y = 132 + i * 72
        p95 = [r["success_ms"]["p95"] / 1000 for r in runs]
        reject = sum(r["status"].get("503", 0) for r in runs)
        total = sum(r["samples"] for r in runs)
        rejection = reject / total
        content.append(f'''
<text x="30" y="{y + 16}">{label}</text>
<rect x="178" y="{y}" width="{min(p95) * 119:.1f}" height="21" rx="4" fill="{color}"/>
<rect x="{178 + min(p95) * 119:.1f}" y="{y}" width="{(max(p95) - min(p95)) * 119:.1f}" height="21" fill="{color}" opacity=".45"/>
<text x="435" y="{y + 16}">{min(p95):.2f}–{max(p95):.2f} s</text>
<rect x="572" y="{y}" width="{rejection * 240:.1f}" height="21" rx="4" fill="{color}"/>
<text x="665" y="{y + 16}">{rejection:.1%} ({reject}/{total})</text>''')
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="820" height="276" viewBox="0 0 820 276" role="img" aria-labelledby="title description">
<title id="title">Search overload at 15 offered requests per second</title>
<desc id="description">With admission control, accepted p95 fell from 1.69–1.99 seconds to 0.62–0.66 seconds. Rejections rose from zero to 22.5 percent.</desc>
<rect width="820" height="276" rx="14" fill="#121923"/>
<g font-family="system-ui,sans-serif" font-size="15" fill="#edf2f9">
<text x="30" y="42" font-size="23" font-weight="700">Search overload · 15 offered requests/s</text>
<text x="30" y="69" fill="#aab7c9">Two 60-request runs per configuration on the same local corpus</text>
<text x="178" y="108" fill="#aab7c9">Successful p95 latency</text>
<text x="572" y="108" fill="#aab7c9">HTTP 503 share</text>
{"".join(content)}
<text x="30" y="252" fill="#aab7c9">Successful throughput held near 10–11 requests/s in both configurations.</text>
</g></svg>
"""
    (ROOT / "docs/screenshots/overload.svg").write_text(svg)


if __name__ == "__main__":
    main()
