"""Phase 1: what does exhaustive per-second retrieval cost, and how does it scale?

For the dev QVH queries' SigLIP text embeddings, retrieves the top-600 seconds from dense_frames
  exact     sequential scan (no ANN index), over 25 / 50 / 100 % of the library's videos
  hnsw      a temporary HNSW index (halfvec_cosine_ops, m=16, ef_construction=64), ef_search=600
and reports latency (p50/p95), HNSW build time and size, and HNSW recall@600 against exact.
The temporary index is dropped afterwards (the schema keeps dense_frames unindexed).

    backend/.venv/bin/python scripts/phase1_dense_ann.py
    -> eval/results/phase1/dense_ann.json
"""

import json
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from scenepeek.core.config import get_settings
from scenepeek.eval import experiment as ex
from scenepeek.ml import siglip
from sqlalchemy import create_engine, text

K = 600
SQL = (
    "SELECT video_id, t_s FROM dense_frames {where} "
    "ORDER BY embedding <=> CAST(:q AS halfvec) LIMIT :k"
)


def vec(v) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"


def fresh(conn):
    """Close the transaction a plain read auto-opened, so SET LOCAL scopes to the next block."""
    if conn.in_transaction():
        conn.commit()
    return conn.begin()


def timed(conn, sql: str, params: dict, settings: list[str]) -> tuple[float, list]:
    with fresh(conn):
        for st in settings:
            conn.execute(text(st))
        t0 = time.perf_counter()
        rows = conn.execute(text(sql), params).all()
        return (time.perf_counter() - t0) * 1000, rows


def pct(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(p * len(xs)))], 1)


def main() -> None:
    spec = ex.ExperimentSpec.from_yaml(ROOT / "eval/experiments/qvh_val.yaml")
    with ex._sync_session() as s:
        qs, _, _ = ex.load_queries(s, spec)
    qv = [vec(siglip.embed_text(q.text)) for q in qs]
    eng = create_engine(get_settings().sync_database_url)
    out: dict = {"n_queries": len(qv), "k": K}
    exact_off = [
        "SET LOCAL enable_indexscan = off",
        "SET LOCAL enable_bitmapscan = off",
    ]
    with eng.connect() as c:
        vids = [
            r[0]
            for r in c.execute(text("SELECT DISTINCT video_id FROM dense_frames")).all()
        ]
        out["rows"] = c.execute(text("SELECT count(*) FROM dense_frames")).scalar()
        out["videos"] = len(vids)
        random.Random(0).shuffle(vids)
        exact_full: list[list] = []
        out["exact"] = {}
        for frac in (0.25, 0.5, 1.0):
            sub = vids[: int(len(vids) * frac)]
            where = "" if frac == 1.0 else "WHERE video_id = ANY(:v)"
            lat = []
            for q in qv:
                ms, rows = timed(
                    c, SQL.format(where=where), {"q": q, "k": K, "v": sub}, exact_off
                )
                lat.append(ms)
                if frac == 1.0:
                    exact_full.append(rows)
            n_rows = c.execute(
                text("SELECT count(*) FROM dense_frames WHERE video_id = ANY(:v)"),
                {"v": sub},
            ).scalar()
            out["exact"][f"{frac:.2f}"] = {
                "rows": n_rows,
                "p50_ms": pct(lat, 0.5),
                "p95_ms": pct(lat, 0.95),
            }

        t0 = time.perf_counter()
        with fresh(c):
            c.execute(text("SET LOCAL maintenance_work_mem = '512MB'"))
            # serial build: a parallel one needs shared memory beyond Docker's 64 MB /dev/shm
            c.execute(text("SET LOCAL max_parallel_maintenance_workers = 0"))
            c.execute(
                text(
                    "CREATE INDEX tmp_dense_hnsw ON dense_frames USING hnsw "
                    "(embedding halfvec_cosine_ops) WITH (m = 16, ef_construction = 64)"
                )
            )
        out["hnsw_build_s"] = round(time.perf_counter() - t0, 1)
        out["hnsw_size_mb"] = round(
            c.execute(text("SELECT pg_relation_size('tmp_dense_hnsw')")).scalar()
            / 2**20,
            1,
        )
        out["table_size_mb"] = round(
            c.execute(text("SELECT pg_relation_size('dense_frames')")).scalar() / 2**20,
            1,
        )
        try:
            lat, rec = [], []
            for q, ex_rows in zip(qv, exact_full, strict=True):
                ms, rows = timed(
                    c,
                    SQL.format(where=""),
                    {"q": q, "k": K},
                    [
                        f"SET LOCAL hnsw.ef_search = {K}",
                        "SET LOCAL hnsw.iterative_scan = strict_order",
                    ],
                )
                lat.append(ms)
                rec.append(len(set(rows) & set(ex_rows)) / max(1, len(ex_rows)))
            out["hnsw"] = {
                "p50_ms": pct(lat, 0.5),
                "p95_ms": pct(lat, 0.95),
                "recall@600": statistics.mean(rec),
            }
        finally:
            with fresh(c):
                c.execute(text("DROP INDEX IF EXISTS tmp_dense_hnsw"))
    print(json.dumps(out, indent=1))
    (ROOT / "eval/results/phase1/dense_ann.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
