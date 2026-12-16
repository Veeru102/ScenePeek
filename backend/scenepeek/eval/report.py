"""Pretty-print and compare eval reports as markdown tables, with paired-bootstrap CIs."""

import json
import random
from pathlib import Path

COLS = ["mrr", "recall@1", "recall@5", "recall@10", "ndcg@10", "latency_p50_ms", "latency_p95_ms", "n"]
CMP_COLS = ["mrr", "recall@1", "recall@5", "recall@10", "ndcg@10", "latency_p50_ms"]
TEMPORAL_COLS = ["r1@0.5", "r1@0.7", "r5@0.5", "map@0.5", "map"]
DELTA_METRICS = ("mrr", "recall@5")
TEMPORAL_DELTAS = ("r1@0.5", "map")


def _cols(report: dict, base: list[str]) -> list[str]:
    """Temporal-grounding columns appear when the report has them (benchmark runs)."""
    if "r1@0.5" in report.get("overall", {}):
        return base[:1] + TEMPORAL_COLS + base[1:]
    return base


def _deltas(report: dict) -> tuple[str, ...]:
    return DELTA_METRICS + TEMPORAL_DELTAS if "r1@0.5" in report.get("overall", {}) else DELTA_METRICS


def _fmt(v) -> str:
    if isinstance(v, float):
        return f"{v:.3f}" if v <= 1 else f"{v:.0f}"
    return str(v)


def paired_bootstrap(deltas: list[float], n: int = 1000, seed: int = 0) -> tuple[float, float, float]:
    """Mean of per-query deltas with a 95% percentile-bootstrap CI. Deterministic for a given seed."""
    mean, lo, hi, _ = paired_bootstrap_test(deltas, n, seed)
    return mean, lo, hi


def paired_bootstrap_test(
    deltas: list[float], n: int = 10_000, seed: int = 0
) -> tuple[float, float, float, float]:
    """(mean, ci_lo, ci_hi, p): p is the two-sided bootstrap p-value for "mean delta = 0" (twice the
    smaller tail mass of the resampled means at 0)."""
    if not deltas:
        return 0.0, 0.0, 0.0, 1.0
    rng = random.Random(seed)
    m = len(deltas)
    means = sorted(sum(rng.choices(deltas, k=m)) / m for _ in range(n))
    lo = means[int(0.025 * (n - 1))]
    hi = means[int(0.975 * (n - 1))]
    if all(d == 0 for d in deltas):
        return 0.0, 0.0, 0.0, 1.0
    below = sum(1 for x in means if x <= 0) / n
    above = sum(1 for x in means if x >= 0) / n
    return sum(deltas) / m, lo, hi, min(1.0, 2 * min(below, above))


def cluster_bootstrap_test(
    deltas: list[float], clusters: list[str], n: int = 10_000, seed: int = 0
) -> tuple[float, float, float, float]:
    """paired_bootstrap_test resampling whole clusters (e.g. all queries of one video), for queries
    that are not independent. Returns the per-query mean delta, its CI and two-sided p."""
    if not deltas or all(d == 0 for d in deltas):
        return 0.0, 0.0, 0.0, 1.0
    groups: dict[str, list[float]] = {}
    for d, c in zip(deltas, clusters, strict=True):
        groups.setdefault(c, []).append(d)
    sums = [(sum(v), len(v)) for v in groups.values()]
    rng = random.Random(seed)
    k = len(sums)
    means = []
    for _ in range(n):
        draw = rng.choices(sums, k=k)
        means.append(sum(s for s, _ in draw) / sum(c for _, c in draw))
    means.sort()
    lo, hi = means[int(0.025 * (n - 1))], means[int(0.975 * (n - 1))]
    below = sum(1 for x in means if x <= 0) / n
    above = sum(1 for x in means if x >= 0) / n
    return sum(deltas) / len(deltas), lo, hi, min(1.0, 2 * min(below, above))


def holm(pvals: list[float]) -> list[float]:
    """Holm-Bonferroni adjusted p-values (step-down, monotone), same order as the input."""
    order = sorted(range(len(pvals)), key=lambda i: pvals[i])
    adj = [0.0] * len(pvals)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(pvals) - rank) * pvals[i]))
        adj[i] = running
    return adj


def _lane_table(agg: dict) -> list[str]:
    lanes = agg.get("lanes")
    if not lanes:
        return []
    lines = ["", "| lane | hit@10 (alone) | queries only this lane found |", "|---|---|---|"]
    for lane, v in lanes.items():
        lines.append(f"| {lane} | {v['hit@10']:.3f} | {v['unique']} |")
    lines.append(f"| any lane (ceiling) | {agg.get('lane_ceiling', 0.0):.3f} | |")
    return lines


def print_report(report: dict) -> None:
    cols = _cols(report, COLS)
    print(f"\n## {report['name']}  ({report['overall'].get('n', 0)} queries)\n")
    print("| scope | " + " | ".join(cols) + " |")
    print("|---|" + "---|" * len(cols))
    print("| overall | " + " | ".join(_fmt(report["overall"].get(c, "")) for c in cols) + " |")
    for m, agg in report.get("by_modality", {}).items():
        print(f"| {m} | " + " | ".join(_fmt(agg.get(c, "")) for c in cols) + " |")
    print("\n".join(_lane_table(report["overall"])))
    misses = [q for q in report["queries"] if q["first_hit_rank"] is None or q["first_hit_rank"] > 5]
    if misses:
        print("\nQueries with no hit in top 5:")
        for q in misses:
            found_by = [lane for lane, v in (q.get("lanes") or {}).items() if v.get("first_rank")]
            extra = f"  lanes that had it: {', '.join(found_by)}" if found_by else ""
            print(f"  - [{q['id']}] {q['text']}  (first hit: {q['first_hit_rank']}){extra}")


def _delta(metric: str, base_q: dict, q_rows: list[dict]) -> tuple | None:
    pairs = [
        (q[metric], base_q[q["id"]][metric])
        for q in q_rows
        if q["id"] in base_q and metric in q and metric in base_q[q["id"]]
    ]
    if not pairs:
        return None
    return (*paired_bootstrap_test([a - b for a, b in pairs]), len(pairs))


def _delta_line(name: str, metric: str, base_q: dict, q_rows: list[dict], mark: bool = True) -> str | None:
    d = _delta(metric, base_q, q_rows)
    if d is None:
        return None
    mean, lo, hi, _p, n = d
    sig = " *" if mark and (lo > 0 or hi < 0) else ""
    return f"  {name:>20}  Δ{metric} {mean:+.3f}  [95% CI {lo:+.3f}, {hi:+.3f}]  n={n}{sig}"


class NotComparable(Exception):
    pass


def check_comparable(reports: list[dict], force: bool = False) -> list[str]:
    """Every report is paired against the first: refuse when the pairing is meaningless."""
    from scenepeek.eval.provenance import comparability

    notes, errors = [], []
    for r in reports[1:]:
        e, n = comparability(reports[0], r)
        errors += [f"{reports[0]['name']} vs {r['name']}: {x}" for x in e]
        notes += [f"{reports[0]['name']} vs {r['name']}: {x}" for x in n]
    if errors and not force:
        raise NotComparable("not comparable:\n  " + "\n  ".join(errors) + "\n(--force prints them anyway)")
    return [f"NOT COMPARABLE (forced): {e}" for e in errors] + notes


def compare_reports(paths: list[str], force: bool = False) -> None:
    reports = [json.loads(Path(p).read_text()) for p in paths]
    for line in check_comparable(reports, force):
        print(f"! {line}")
    cmp_cols = _cols(reports[0], CMP_COLS)
    print("\n| config | " + " | ".join(cmp_cols) + " |")
    print("|---|" + "---|" * len(cmp_cols))
    for r in reports:
        print(f"| {r['name']} | " + " | ".join(_fmt(r["overall"].get(c, "")) for c in cmp_cols) + " |")
    if len(reports) < 2:
        return

    base = reports[0]
    base_q = {q["id"]: q for q in base["queries"]}
    tests = []
    for r in reports[1:]:
        for metric in _deltas(base):
            d = _delta(metric, base_q, r["queries"])
            if d:
                tests.append((r["name"], metric, *d))
    adj = holm([t[5] for t in tests])
    print(
        f"\nPaired bootstrap vs {base['name']} (10k resamples; Holm-Bonferroni over all {len(tests)} "
        "deltas below, * = adjusted p < 0.05):"
    )
    for (name, metric, mean, lo, hi, p, n), pa in zip(tests, adj, strict=True):
        sig = " *" if pa < 0.05 else ""
        print(
            f"  {name:>20}  Δ{metric} {mean:+.3f}  [95% CI {lo:+.3f}, {hi:+.3f}]  "
            f"p={p:.4f} p_holm={pa:.4f}  n={n}{sig}"
        )

    modalities = sorted({m for r in reports for m in r.get("by_modality", {})})
    if modalities:
        print("\nPer-group deltas below are exploratory: unadjusted 95% CIs, no significance claimed.")
    for m in modalities:
        print(f"\n### {m}\n")
        print("| config | " + " | ".join(cmp_cols) + " |")
        print("|---|" + "---|" * len(cmp_cols))
        for r in reports:
            agg = r.get("by_modality", {}).get(m, {})
            print(f"| {r['name']} | " + " | ".join(_fmt(agg.get(c, "")) for c in cmp_cols) + " |")
        for r in reports[1:]:
            rows = [q for q in r["queries"] if q["modality"] == m]
            line = _delta_line(r["name"], "mrr", base_q, rows, mark=False)
            if line:
                print(line)

    print(f"\nPer-query MRR changes vs {base['name']}:")
    for r in reports[1:]:
        for q in r["queries"]:
            b = base_q.get(q["id"])
            if b and abs(q["mrr"] - b["mrr"]) > 1e-9:
                print(f"  {r['name']:>16} [{q['id']}] {b['mrr']:.2f} -> {q['mrr']:.2f}  {q['text'][:60]}")
