"""Dense-lane retrieval work and recall on a session-local snapshot of the real index."""

import argparse
import json
import pickle
import random
import statistics
from pathlib import Path
from time import perf_counter

from benchmark_search_load import distribution
from sqlalchemy import create_engine, text

from scenepeek.core.config import get_settings
from scenepeek.search.candidates import _vec

ROOT = Path(__file__).resolve().parents[1]
K = 600
SCOPES = (("library", None), ("quarter", 0.25), ("small", 0.01))


def scan(conn, vectors, videos, ef_search=None):
    where = "WHERE video_id = ANY(:videos)" if videos is not None else ""
    sql = f"""
        SELECT video_id, t_s FROM phase6_dense {where}
        ORDER BY embedding <=> CAST(:vector AS halfvec) LIMIT :k
    """
    # The exact reference is measured before an ANN index exists in this session.
    if ef_search is not None:
        conn.exec_driver_sql(f"SET LOCAL hnsw.ef_search = {ef_search:d}")
        conn.exec_driver_sql("SET LOCAL hnsw.iterative_scan = strict_order")
    all_rows, milliseconds = [], []
    for vector in vectors:
        params = {"vector": vector, "videos": videos, "k": K}
        start = perf_counter()
        rows = conn.execute(text(sql), params).all()
        milliseconds.append((perf_counter() - start) * 1000)
        all_rows.append(set(rows))
    plan = conn.execute(
        text("EXPLAIN (FORMAT JSON) " + sql),
        {"vector": vectors[0], "videos": videos, "k": K},
    ).scalar_one()[0]["Plan"]
    return distribution(milliseconds), all_rows, plan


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
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "CREATE TEMP TABLE phase6_dense ON COMMIT DROP AS TABLE dense_frames"
        )
        conn.exec_driver_sql("CREATE INDEX ON phase6_dense (video_id)")
        conn.exec_driver_sql("ANALYZE phase6_dense")
        version = conn.execute(
            text(
                "SELECT current_setting('server_version'), extversion "
                "FROM pg_extension WHERE extname='vector'"
            )
        ).one()
        videos = (
            conn.exec_driver_sql(
                "SELECT DISTINCT video_id FROM phase6_dense ORDER BY video_id"
            )
            .scalars()
            .all()
        )
        random.Random(6).shuffle(videos)
        result = {
            "postgres": version[0],
            "pgvector": version[1],
            "query_count": len(vectors),
            "k": K,
            "scope": {},
            "table_bytes": conn.exec_driver_sql(
                "SELECT pg_relation_size('phase6_dense')"
            ).scalar_one(),
        }
        references = {}
        for name, fraction in SCOPES:
            scoped = (
                None
                if fraction is None
                else videos[: max(1, int(len(videos) * fraction))]
            )
            where = "" if scoped is None else "WHERE video_id = ANY(:videos)"
            rows = conn.execute(
                text(f"SELECT count(*) FROM phase6_dense {where}"), {"videos": scoped}
            ).scalar_one()
            ms, reference, plan = scan(conn, vectors, scoped)
            references[name] = (scoped, reference)
            result["scope"][name] = {
                "rows": rows,
                "exact_ms": ms,
                "exact_plan": plan,
                "ann": {},
            }
            print(f"{name}: {rows} rows, exact {ms}", flush=True)
        conn.exec_driver_sql("SET LOCAL maintenance_work_mem = '640MB'")
        conn.exec_driver_sql("SET LOCAL max_parallel_maintenance_workers = 0")
        start = perf_counter()
        conn.exec_driver_sql(
            "CREATE INDEX phase6_dense_hnsw ON phase6_dense USING hnsw "
            "(embedding halfvec_cosine_ops) WITH (m=16, ef_construction=64)"
        )
        result["build_s"] = perf_counter() - start
        result["hnsw_bytes"] = conn.exec_driver_sql(
            "SELECT pg_relation_size('phase6_dense_hnsw')"
        ).scalar_one()
        print(f"HNSW built in {result['build_s']:.1f}s", flush=True)
        for name, (scoped, reference) in references.items():
            for budget in (80, 240, 600):
                ms, rows, plan = scan(conn, vectors, scoped, budget)
                result["scope"][name]["ann"][str(budget)] = {
                    "ms": ms,
                    "mean_recall": statistics.mean(
                        len(a & b) / len(a)
                        for a, b in zip(reference, rows, strict=True)
                    ),
                    "min_returned": min(map(len, rows)),
                    "plan": plan,
                }
                print(f"{name}: ef={budget}, {ms}", flush=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
