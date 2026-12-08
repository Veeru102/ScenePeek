"""Stale-worker protection: a worker that stalls past its lease (laptop sleep, GC pause, partition)
is reaped and the job re-leased. When the stalled worker wakes up, none of its writes may land:
not its results, not its completion, not its failure bookkeeping."""

import threading
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from scenepeek.jobs import queue as q
from scenepeek.jobs.registry import JobContext, job
from scenepeek.jobs.worker import Worker
from scenepeek.models import Segment, Utterance, Video, VideoChunk
from scenepeek.models.chunk import ChunkStatus
from scenepeek.pipeline.index import record_chunk_error

_gates: dict[str, threading.Event] = {}


@job("fenced_write", queue="ml")
def _fenced_write(ctx, payload):
    """Mirrors index_chunk: expensive work (here: waiting on a gate), then one fenced write tx."""
    _gates[ctx.worker_id].wait(10)
    with ctx.session() as s:
        ctx.fence(s)
        s.execute(text("DELETE FROM utterances WHERE chunk_id = :c"), {"c": payload["chunk_id"]})
        for i in range(3):
            s.add(
                Utterance(
                    video_id=payload["video_id"],
                    chunk_id=payload["chunk_id"],
                    start_s=i,
                    end_s=i + 1,
                    text=f"{ctx.worker_id} {i}",
                    words=[],
                )
            )
        s.commit()


def _seed(engine):
    with Session(engine) as s:
        v = Video(title="v", original_key="k", status="processing")
        s.add(v)
        s.flush()
        c = VideoChunk(video_id=v.id, index=0, start_s=0, end_s=60, status=ChunkStatus.RUNNING)
        s.add(c)
        s.commit()
        return v.id, c.id


def _enqueue(engine, type="noop", payload=None, **kw):
    with engine.begin() as conn:
        return q.enqueue_sync(conn, type, payload or {}, idempotency_key=str(uuid.uuid4()), **kw)


def _stall_and_reap(engine, job_id):
    """What the world looks like after a worker went silent for longer than the lease."""
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE jobs SET heartbeat_at = now() - interval '1 hour' WHERE id = :id"), {"id": job_id}
        )
        assert [r["id"] for r in q.reap(conn, 90)] == [job_id]


def _job_row(engine, job_id):
    with engine.connect() as conn:
        return conn.execute(
            text("SELECT status, locked_by, attempts FROM jobs WHERE id = :id"), {"id": job_id}
        ).one()


def test_reaped_worker_cannot_heartbeat_complete_or_fail(engine):
    jid = _enqueue(engine, max_attempts=5)
    with engine.begin() as conn:
        zombie = q.lease(conn, "w1", ["cpu"])
    _stall_and_reap(engine, jid)
    with engine.begin() as conn:
        fresh = q.lease(conn, "w2", ["cpu"])
    assert fresh["id"] == jid and fresh["attempts"] == 2

    with engine.begin() as conn:
        assert q.heartbeat(conn, zombie) is False
        assert q.complete(conn, zombie) is False
        assert q.fail(conn, zombie, "late failure") == "fenced"
        with pytest.raises(q.LeaseLost):
            q.fence(conn, zombie)
    assert tuple(_job_row(engine, jid)) == ("running", "w2", 2)  # untouched by the zombie

    with engine.begin() as conn:
        assert q.heartbeat(conn, fresh) is True
        q.fence(conn, fresh)
        assert q.complete(conn, fresh) is True
    assert _job_row(engine, jid).status == "succeeded"


def test_late_completion_cannot_resurrect_a_dead_job(engine):
    jid = _enqueue(engine, max_attempts=1)
    with engine.begin() as conn:
        zombie = q.lease(conn, "w1", ["cpu"])
    _stall_and_reap(engine, jid)  # attempts exhausted -> dead
    assert _job_row(engine, jid).status == "dead"
    with engine.begin() as conn:
        assert q.complete(conn, zombie) is False
    assert _job_row(engine, jid).status == "dead"


def test_fence_blocks_the_reaper_until_the_write_commits(engine):
    """The lease check and the result writes are atomic: the reaper cannot requeue mid-commit."""
    jid = _enqueue(engine)
    with engine.begin() as conn:
        j = q.lease(conn, "w1", ["cpu"])
        conn.execute(
            text("UPDATE jobs SET heartbeat_at = now() - interval '1 hour' WHERE id = :id"), {"id": jid}
        )
    writer = engine.connect()
    tx = writer.begin()
    q.fence(writer, j)
    with engine.connect() as reaper:
        reaper.execute(text("SET lock_timeout = '200ms'"))
        with pytest.raises(OperationalError):  # blocked on the fenced row lock
            q.reap(reaper, 90)
        reaper.rollback()
    tx.commit()
    writer.close()


def test_stalled_worker_end_to_end_writes_nothing(engine):
    vid, cid = _seed(engine)
    jid = _enqueue(
        engine, "fenced_write", {"video_id": str(vid), "chunk_id": str(cid)}, queue="ml", max_attempts=3
    )
    w1, w2 = Worker(queues=["ml"], worker_id="w1"), Worker(queues=["ml"], worker_id="w2")
    w1.engine = w2.engine = engine
    _gates["w1"], _gates["w2"] = threading.Event(), threading.Event()

    first = w1._lease()
    t = threading.Thread(target=w1._run_job, args=(first,))
    t.start()  # w1 is now "stalled" inside the handler, holding the lease, not heartbeating

    _stall_and_reap(engine, jid)
    second = w2._lease()
    assert second["id"] == jid
    _gates["w2"].set()
    w2._run_job(second)  # the new attempt does the work and completes

    _gates["w1"].set()  # the stalled worker wakes up and tries to write its stale results
    t.join(10)
    assert not t.is_alive()

    with Session(engine) as s:
        texts = sorted(u.text for u in s.query(Utterance).filter(Utterance.chunk_id == cid))
    assert texts == ["w2 0", "w2 1", "w2 2"]  # w1's write was rejected; no duplicates
    assert tuple(_job_row(engine, jid)) == ("succeeded", "w2", 2)


def test_reaped_attempt_does_not_touch_chunk_state(engine):
    vid, cid = _seed(engine)
    jid = _enqueue(engine, max_attempts=1)
    with engine.begin() as conn:
        zombie = q.lease(conn, "w1", ["cpu"])
    _stall_and_reap(engine, jid)
    ctx = JobContext(engine=engine, job=zombie, worker_id="w1", log=None)
    record_chunk_error(ctx, cid, RuntimeError("late"))  # would mark the chunk FAILED (final attempt)
    with Session(engine) as s:
        c = s.get(VideoChunk, cid)
        assert c.status == ChunkStatus.RUNNING and c.error is None


def test_segments_are_unique_per_chunk_position(engine):
    vid, cid = _seed(engine)
    with Session(engine) as s:
        s.add(Segment(video_id=vid, chunk_id=cid, index=0, start_s=0, end_s=10))
        s.commit()
        s.add(Segment(video_id=vid, chunk_id=cid, index=0, start_s=0, end_s=10))
        with pytest.raises(IntegrityError):
            s.commit()
