"""Postgres-backed durable job queue.

Leasing uses `FOR UPDATE SKIP LOCKED` so any number of workers can pull concurrently without
double-processing. Running jobs heartbeat; a reaper requeues jobs whose worker went silent.
"""

import random
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncSession

from scenepeek.core.metrics import JOB_RETRIES, JOBS_TOTAL


class NonRetryableError(Exception):
    """Raise from a handler to send the job straight to `dead`."""


class LeaseLost(Exception):
    """This worker no longer owns the job (it stalled past the lease and was reaped, and the job may
    already be running elsewhere). Whatever it computed must not be written."""


_ENQUEUE_SQL = text(
    """
    INSERT INTO jobs (id, type, queue, payload, idempotency_key, status, priority, max_attempts,
                      run_after, video_id)
    VALUES (:id, :type, :queue, CAST(:payload AS jsonb), :key, 'queued', :priority, :max_attempts,
            COALESCE(:run_after, now()), :video_id)
    ON CONFLICT (idempotency_key) DO NOTHING
    RETURNING id
    """
)

# Offline work (priority < 0: benchmark imports, backfills) is leased only while fewer than
# :offline_budget offline jobs are running cluster-wide, so a bulk import cannot occupy every
# worker when an interactive upload arrives. :min_priority lets a worker refuse offline work
# entirely (a reserved interactive worker).
_LEASE_SQL = text(
    """
    UPDATE jobs SET status = 'running', locked_by = :worker, locked_at = now(),
                    heartbeat_at = now(), started_at = COALESCE(started_at, now()),
                    attempts = attempts + 1
    WHERE id = (
        SELECT id FROM jobs
        WHERE status = 'queued' AND queue = ANY(:queues) AND run_after <= now()
          AND priority >= :min_priority
          AND (priority >= 0 OR CAST(:offline_budget AS integer) IS NULL
               OR (SELECT count(*) FROM jobs WHERE status = 'running' AND priority < 0)
                  < CAST(:offline_budget AS integer))
        ORDER BY priority DESC, created_at
        FOR UPDATE SKIP LOCKED
        LIMIT 1
    )
    RETURNING id, type, queue, payload, attempts, max_attempts, video_id, priority, locked_by
    """
)

# Fencing: every write a worker makes on behalf of a job is conditioned on still holding the lease,
# identified by (locked_by, attempts). A worker that stalled past the lease (laptop sleep, GC pause,
# partition) was reaped and the job re-leased; its late heartbeat/complete/fail must be no-ops.
_OWNED = "id = :id AND status = 'running' AND locked_by = :worker AND attempts = :attempt"

_HEARTBEAT_SQL = text(f"UPDATE jobs SET heartbeat_at = now() WHERE {_OWNED} RETURNING id")

_FENCE_SQL = text(f"SELECT id FROM jobs WHERE {_OWNED} FOR UPDATE")

# locked_by is kept on success so the System page can attribute work to workers
_COMPLETE_SQL = text(f"UPDATE jobs SET status = 'succeeded', finished_at = now() WHERE {_OWNED} RETURNING id")

_RETRY_SQL = text(
    f"""
    UPDATE jobs SET status = 'queued', run_after = now() + make_interval(secs => :delay), last_error = :error,
                    locked_by = NULL, locked_at = NULL, heartbeat_at = NULL
    WHERE {_OWNED}
    RETURNING id
    """
)

_DEAD_SQL = text(
    f"""
    UPDATE jobs SET status = 'dead', finished_at = now(), last_error = :error,
                    locked_by = NULL WHERE {_OWNED}
    RETURNING id
    """
)

_REAP_SQL = text(
    """
    WITH expired AS (
        SELECT id FROM jobs
        WHERE status = 'running' AND heartbeat_at < now() - make_interval(secs => :timeout)
        FOR UPDATE SKIP LOCKED
    )
    UPDATE jobs SET status = CASE WHEN attempts >= max_attempts THEN 'dead' ELSE 'queued' END,
                    last_error = 'lease expired: worker ' || COALESCE(locked_by, '?') || ' went silent',
                    locked_by = NULL, locked_at = NULL, heartbeat_at = NULL
    WHERE id IN (SELECT id FROM expired)
    RETURNING id, type, status, payload, video_id, last_error
    """
)

_STATS_SQL = text("SELECT queue, status, count(*) FROM jobs GROUP BY queue, status")


def _params(
    type: str,
    payload: dict[str, Any],
    idempotency_key: str,
    queue: str,
    priority: int,
    max_attempts: int,
    run_after: datetime | None,
    video_id: uuid.UUID | str | None,
) -> dict[str, Any]:
    import json

    return {
        "id": uuid.uuid4(),
        "type": type,
        "queue": queue,
        "payload": json.dumps(payload),
        "key": idempotency_key,
        "priority": priority,
        "max_attempts": max_attempts,
        # NULL -> DB now(): lease() compares against the DB clock, so a Python timestamp here
        # makes a job invisible for as long as the two clocks disagree (flaky lease-after-enqueue).
        "run_after": run_after,
        "video_id": uuid.UUID(str(video_id)) if video_id else None,
    }


async def enqueue(
    session: AsyncSession,
    type: str,
    payload: dict[str, Any],
    *,
    idempotency_key: str,
    queue: str = "cpu",
    priority: int = 0,
    max_attempts: int = 3,
    run_after: datetime | None = None,
    video_id: uuid.UUID | str | None = None,
) -> uuid.UUID | None:
    """Async enqueue (API side). Returns the new job id or None if the key already existed."""
    r = await session.execute(
        _ENQUEUE_SQL,
        _params(type, payload, idempotency_key, queue, priority, max_attempts, run_after, video_id),
    )
    row = r.first()
    return row[0] if row else None


def enqueue_sync(
    conn: Connection,
    type: str,
    payload: dict[str, Any],
    *,
    idempotency_key: str,
    queue: str = "cpu",
    priority: int = 0,
    max_attempts: int = 3,
    run_after: datetime | None = None,
    video_id: uuid.UUID | str | None = None,
) -> uuid.UUID | None:
    r = conn.execute(
        _ENQUEUE_SQL,
        _params(type, payload, idempotency_key, queue, priority, max_attempts, run_after, video_id),
    )
    row = r.first()
    return row[0] if row else None


def lease(
    conn: Connection,
    worker_id: str,
    queues: list[str],
    *,
    min_priority: int = -(2**31),
    offline_budget: int | None = None,
) -> dict[str, Any] | None:
    row = (
        conn.execute(
            _LEASE_SQL,
            {
                "worker": worker_id,
                "queues": queues,
                "min_priority": min_priority,
                "offline_budget": offline_budget,
            },
        )
        .mappings()
        .first()
    )
    return dict(row) if row else None


def _token(job: dict[str, Any]) -> dict[str, Any]:
    return {"id": job["id"], "worker": job["locked_by"], "attempt": job["attempts"]}


def heartbeat(conn: Connection, job: dict[str, Any]) -> bool:
    """Extend the lease. False means it was lost (reaped, possibly re-leased by another worker)."""
    return conn.execute(_HEARTBEAT_SQL, _token(job)).first() is not None


def fence(conn: Connection, job: dict[str, Any]) -> None:
    """Call first inside a transaction that writes a job's results. Row-locks the job so the reaper
    cannot requeue it mid-commit, and raises LeaseLost (roll back!) if this worker no longer owns it."""
    if conn.execute(_FENCE_SQL, _token(job)).first() is None:
        raise LeaseLost(f"job {job['id']} attempt {job['attempts']} is no longer owned by {job['locked_by']}")


def complete(conn: Connection, job: dict[str, Any]) -> bool:
    """False if the lease was lost: the job's terminal state belongs to whoever holds it now."""
    ok = conn.execute(_COMPLETE_SQL, _token(job)).first() is not None
    JOBS_TOTAL.labels(type=job["type"], status="succeeded" if ok else "fenced").inc()
    return ok


def backoff_delay(attempts: int, base: float = 5.0, cap: float = 300.0) -> float:
    return min(cap, base * (2 ** max(0, attempts - 1))) + random.uniform(0, 2)


def fail(conn: Connection, job: dict[str, Any], error: str, *, retryable: bool = True) -> str:
    """Mark a job failed. Returns the resulting status ('queued', 'dead', or 'fenced' when the lease
    was already lost and nothing was written)."""
    error = error[:4000]
    if retryable and job["attempts"] < job["max_attempts"]:
        delay = backoff_delay(job["attempts"])
        if conn.execute(_RETRY_SQL, {**_token(job), "error": error, "delay": delay}).first() is None:
            JOBS_TOTAL.labels(type=job["type"], status="fenced").inc()
            return "fenced"
        JOB_RETRIES.labels(type=job["type"]).inc()
        JOBS_TOTAL.labels(type=job["type"], status="retried").inc()
        return "queued"
    if conn.execute(_DEAD_SQL, {**_token(job), "error": error}).first() is None:
        JOBS_TOTAL.labels(type=job["type"], status="fenced").inc()
        return "fenced"
    JOBS_TOTAL.labels(type=job["type"], status="dead").inc()
    return "dead"


def reap(conn: Connection, timeout_s: float) -> list[dict[str, Any]]:
    rows = conn.execute(_REAP_SQL, {"timeout": timeout_s}).mappings().all()
    return [dict(r) for r in rows]


def stats(conn: Connection) -> dict[tuple[str, str], int]:
    return {(q, s): n for q, s, n in conn.execute(_STATS_SQL)}
