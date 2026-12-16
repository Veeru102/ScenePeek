"""Replay Phase 2 outputs for exploratory routing and candidate diagnostics."""

import json
import pickle
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "eval/results/heldout"


def labels():
    with (ROOT / "data/qvhighlights/highlight_val_release.jsonl").open() as stream:
        return {str(row["qid"]): row["vid"] for row in map(json.loads, stream)}


def replay(dataset, metric, truth):
    arms = {}
    for arm in ("a", "s", "p2"):
        report = json.loads((REPORTS / f"p2_heldout_{dataset}_{arm}.json").read_text())
        arms[arm] = {r["id"]: r for r in report["queries"]}
    ids = sorted(arms["a"])
    if any(set(rows) != set(ids) for rows in arms.values()):
        raise ValueError("Expected the same query IDs in all three arms")

    def summarize(selection):
        rows = [arms[arm][qid] for arm, qid in zip(selection, ids, strict=True)]
        return {
            metric: statistics.mean(r[metric] for r in rows),
            "latency_p50_ms_replay": statistics.median(r["latency_ms"] for r in rows),
            "learned_fraction": selection.count("p2") / len(ids),
        }

    missing = []
    for qid in ids:
        row = arms["a"][qid]
        video = truth(qid)
        if video not in {h["video"] for h in row["hits"][:10]}:
            missing.append(row)
    return {
        "n": len(ids),
        "fixed": {arm: summarize([arm] * len(ids)) for arm in arms},
        "text_cue_policy": summarize(
            [
                "p2" if {"speech", "ocr"}.intersection(arms["a"][qid]["cues"]) else "a"
                for qid in ids
            ]
        ),
        "label_oracle": statistics.mean(
            max(arms[a][q][metric] for a in arms) for q in ids
        ),
        "top10_misses": {
            "total": len(missing),
            "relevant_segment_in_some_lane": sum(r["lane_ceiling"] for r in missing),
            "by_lane": {
                lane: sum(r["lanes"][lane]["first_rank"] is not None for r in missing)
                for lane in arms["a"][ids[0]]["lanes"]
            },
        },
    }


def candidate_depth():
    with (ROOT / "data/features/rank/p2_dev_corpus.pkl").open("rb") as stream:
        queries = pickle.load(stream)["queries"]
    out = {"queries": len(queries)}
    for depth in (10, 20):
        counts = [0, 0, 0, 0]
        for row in queries:
            truth = set(row["gt"])
            default = any(
                v in truth and r < depth for v, r in row["rank_default"].items()
            )
            dense = any(v in truth and r < depth for v, r in row["rank_dense"].items())
            counts[int(default) + 2 * int(dense)] += 1
        out[str(depth)] = dict(
            zip(("neither", "default_only", "dense_only", "both"), counts, strict=True)
        )
    return out


def main():
    qvh = labels()
    result = {
        "qvh_dev_candidate_depth": candidate_depth(),
        "qvh": replay("qvh", "map", qvh.__getitem__),
        "chapters": replay("chapters", "c@1", lambda qid: qid.rsplit("#", 1)[0]),
    }
    output = ROOT / "eval/results/phase3/replay.json"
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(output.read_text())


if __name__ == "__main__":
    main()
