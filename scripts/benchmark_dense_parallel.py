"""Compare exact dense scan parallelism and result parity at independent client counts."""

import argparse
import json
import pickle
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

from benchmark_search_load import distribution
from sqlalchemy import create_engine, text

from scenepeek.core.config import get_settings
from scenepeek.search.candidates import _vec

ROOT = Path(__file__).resolve().parents[1]
SCAN = """
    SELECT video_id, t_s
    FROM dense_frames
    ORDER BY embedding <=> CAST(:q AS halfvec), video_id, t_s
    LIMIT 600
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--queries", type=int, default=24)
    args = parser.parse_args()
    with (ROOT / "data/features/rank/p2_dev_corpus.pkl").open("rb") as stream:
        cache = pickle.load(stream)
    vectors = [
        _vec(row["q_sig"])
        for row in random.Random(6).sample(cache["queries"], args.queries)
    ]
    del cache
    engine = create_engine(get_settings().sync_database_url)
    reference = None
    runs = []
    for concurrency in (1, 4, 8):
        for parallel in (2, 0, 1):

            def query(vector, parallel=parallel):
                start = perf_counter()
                with engine.begin() as conn:
                    conn.exec_driver_sql(
                        f"SET LOCAL max_parallel_workers_per_gather = {parallel:d}"
                    )
                    rows = conn.execute(text(SCAN), {"q": vector}).all()
                return rows, (perf_counter() - start) * 1000

            started = perf_counter()
            with ThreadPoolExecutor(max_workers=concurrency) as executor:
                pairs = list(executor.map(query, vectors))
            elapsed = perf_counter() - started
            rows, ms = zip(*pairs, strict=True)
            if reference is None:
                reference = rows
            with engine.begin() as conn:
                conn.exec_driver_sql(
                    f"SET LOCAL max_parallel_workers_per_gather = {parallel:d}"
                )
                plan = conn.execute(
                    text("EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON) " + SCAN),
                    {"q": vectors[0]},
                ).scalar_one()[0]
            entry = {
                "concurrency": concurrency,
                "parallel_workers": parallel,
                "rps": len(vectors) / elapsed,
                "latency_ms": distribution(ms),
                "identical_to_reference": sum(
                    a == b for a, b in zip(reference, rows, strict=True)
                ),
                "plan": plan,
            }
            runs.append(entry)
            print(
                f"c={concurrency} workers={parallel} rps={entry['rps']:.1f} p95={entry['latency_ms']['p95']}",
                flush=True,
            )
    args.output.write_text(
        json.dumps({"query_count": len(vectors), "runs": runs}, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
