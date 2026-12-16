"""Exploratory corpus retrieval on retired Chapters test, with known positive pairs only."""

import argparse
import itertools
import json
import random
import statistics
from collections import defaultdict
from pathlib import Path
from time import perf_counter

import httpx
from phase4_sequence_benchmark import hit, overlaps, run_search
from scenepeek.eval.experiment import _sync_session
from scenepeek.models import Dataset, DatasetVideo, Video
from scenepeek.search.composition import match_sequences
from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
MAX_GAP_S = 60


def corpus():
    with _sync_session() as session:
        rows = session.execute(
            select(DatasetVideo.external_id, DatasetVideo.video_id)
            .join(Dataset, DatasetVideo.dataset_id == Dataset.id)
            .join(Video, Video.id == DatasetVideo.video_id)
            .where(
                Dataset.name == "chapters",
                DatasetVideo.split == "test",
                Video.status == "ready",
            )
        )
        return {source: str(video_id) for source, video_id in rows}


def samples(sources):
    grouped = defaultdict(list)
    with (ROOT / "eval/benchmarks/chapters/test.jsonl").open() as stream:
        for row in map(json.loads, stream):
            if row["vid"] in sources and len(row["relevant_windows"]) == 1:
                grouped[row["vid"]].append((row["query"], row["relevant_windows"][0]))
    pairs = []
    for source, events in sorted(grouped.items()):
        candidates = [
            (a, b)
            for a, b in itertools.permutations(events, 2)
            if a[0] != b[0] and 0 <= b[1][0] - a[1][1] <= MAX_GAP_S
        ]
        if candidates:
            a, b = min(candidates, key=lambda p: (p[0][1][0], p[1][1][0]))
            pairs.append((source, a, b))
    random.Random(41).shuffle(pairs)
    return pairs[:16]


def evaluate(client, ids, source, a, b):
    a_text, a_window = a
    b_text, b_window = b
    target = ids[source]
    collection = list(ids.values())
    seq = (
        client.post(
            "/api/search/sequence",
            json={
                "first": a_text,
                "second": b_text,
                "max_gap_s": MAX_GAP_S,
                "video_ids": collection,
            },
        )
        .raise_for_status()
        .json()
    )
    left, right = (run_search(client, q, collection) for q in (a_text, b_text))
    left_hits, right_hits = (
        [hit(h) for h in report["hits"]] for report in (left, right)
    )
    started = perf_counter()
    unordered = match_sequences(left_hits, right_hits, 0, MAX_GAP_S, ordered=False)
    join_ms = (perf_counter() - started) * 1000
    ordered_only = match_sequences(
        left_hits, right_hits, 0, MAX_GAP_S, reject_reverse=False
    )
    unsplit = run_search(client, f"{a_text} before {b_text}", collection)

    def correct(pair):
        return bool(
            pair
            and all(
                pred.video.id == target and overlaps(pred, window)
                for pred, window in zip(pair, (a_window, b_window), strict=True)
            )
        )

    top = hit(unsplit["hits"][0]) if unsplit["hits"] else None
    return {
        "source": source,
        "video_coverage": all(
            any(h.video.id == target for h in hits) for hits in (left_hits, right_hits)
        ),
        "span_coverage": all(
            any(h.video.id == target and overlaps(h, window) for h in hits)
            for hits, window in ((left_hits, a_window), (right_hits, b_window))
        ),
        "unsplit": bool(
            top
            and top.video.id == target
            and top.start_s <= sum(a_window) / 2
            and top.end_s >= sum(b_window) / 2
        ),
        "unordered": bool(
            unordered and correct((unordered[0].first, unordered[0].second))
        ),
        "ordered_only": bool(
            ordered_only and correct((ordered_only[0].first, ordered_only[0].second))
        ),
        "sequence": bool(
            seq["hits"]
            and correct(tuple(hit(seq["hits"][0][k]) for k in ("first", "second")))
        ),
        "latency_ms": {
            "unsplit": unsplit["timings_ms"]["total"],
            "unordered": left["timings_ms"]["total"]
            + right["timings_ms"]["total"]
            + join_ms,
            "sequence": seq["timings_ms"]["total"],
            "match": seq["timings_ms"]["match"],
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8015")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    ids = corpus()
    with httpx.Client(base_url=args.url, timeout=120) as client:
        run_search(client, "warm up", list(ids.values()))
        rows = [evaluate(client, ids, *case) for case in samples(ids)]
    p50 = {
        arm: statistics.median(r["latency_ms"][arm] for r in rows)
        for arm in rows[0]["latency_ms"]
    }
    p95 = {
        arm: statistics.quantiles(
            [r["latency_ms"][arm] for r in rows], n=100, method="inclusive"
        )[94]
        for arm in p50
    }
    args.output.write_text(
        json.dumps(
            {"corpus_videos": len(ids), "p50_ms": p50, "p95_ms": p95, "queries": rows},
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
