"""Video-scope pilot on pairs of existing chapter queries with disjoint windows."""

import itertools
import json
from collections import defaultdict

from phase3_boundary_oracle import ROOT, centre_in, curves, load
from scenepeek.search import localize, tempo


def join(left, right, ordered):
    """Highest-scored same-video pair, optionally requiring A to finish before B."""
    return max(
        (
            (a, b)
            for a, b in itertools.product(left, right)
            if not ordered or a.end_s <= b.start_s
        ),
        key=lambda pair: sum(span.score for span in pair),
        default=None,
    )


def evaluate(rows, model, channel):
    videos = defaultdict(list)
    for row in rows:
        if len(row["gt"]) == 1:
            videos[row["video"]].append(row)
    counts = defaultdict(int)
    for examples in videos.values():
        proposals = {
            e["qid"]: localize.localize(
                e["ts"],
                {channel: localize.zscore(curves(e, model)[channel])},
                {channel: 1},
                delta=0.5,
                k=5,
            )
            for e in examples
        }
        for a, b in itertools.permutations(examples, 2):
            if a["gt"][0][1] > b["gt"][0][0]:
                continue
            counts["pairs"] += 1
            pa, pb = proposals[a["qid"]], proposals[b["qid"]]

            def correct(pair, a=a, b=b):
                return pair is not None and all(
                    centre_in((span.start_s, span.end_s), query["gt"])
                    for span, query in zip(pair, (a, b), strict=True)
                )

            counts["unordered_correct"] += correct(join(pa, pb, ordered=False))
            forward = join(pa, pb, ordered=True)
            reverse = join(pb, pa, ordered=True)
            counts["ordered_correct"] += correct(forward)
            counts["ordered_oracle"] += any(
                x.end_s <= y.start_s and correct((x, y))
                for x, y in itertools.product(pa, pb)
            )
            counts["reverse_has_pair"] += reverse is not None
            if forward is not None:
                counts["forward_beats_reverse"] += reverse is None or (
                    sum(span.score for span in forward)
                    > sum(span.score for span in reverse)
                )
    return {"videos": len(videos), **counts}


def main():
    model = tempo.Tempo.load("qc_loc")
    result = {}
    for dataset, cache in (
        ("chapters_dev", "p2_chapters_dev.pkl"),
        ("chapters_test_retired", "p3_chapters_test_a.pkl"),
    ):
        rows = load([cache])
        result[dataset] = {c: evaluate(rows, model, c) for c in ("siglip", "learned")}
    dest = ROOT / "eval/results/phase3/composition.json"
    dest.write_text(json.dumps(result, indent=2) + "\n")
    print(dest.read_text())


if __name__ == "__main__":
    main()
