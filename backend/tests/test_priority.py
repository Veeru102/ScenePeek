"""Band invariants: no job of a higher band ever ranks below a job of a lower band, and the
online/offline split (priority >= 0) follows the band, whatever the chunk index."""

import uuid

from sqlalchemy import text

from scenepeek.jobs import priority as P
from scenepeek.jobs import queue as q

ORDER = [P.INTERACTIVE, P.NORMAL, P.BENCHMARK, P.FETCH, P.BACKFILL]  # highest first
# every way a job priority is derived from a band in the pipeline
OFFSETS = (0, +5, +10, -10)  # chunk jobs, build_timeline, probe/retry, encode_temporal
INDICES = list(range(0, 2000)) + [10_000, 100_000, P.MAX_SEQ, 10 * P.MAX_SEQ]


def _all(band: int) -> list[int]:
    if band == P.FETCH:
        return [P.FETCH]
    return [P.chunk_priority(band, i) + off for i in INDICES for off in OFFSETS] + [band + 5, band + 10]


def test_bands_never_overlap_for_any_chunk_index():
    ranges = {b: (min(_all(b)), max(_all(b))) for b in ORDER}
    for hi, lo in zip(ORDER, ORDER[1:], strict=False):
        assert ranges[hi][0] > ranges[lo][1], (hi, lo, ranges[hi], ranges[lo])


def test_online_offline_split_follows_band_and_band_of_inverts():
    for b in ORDER:
        for p in _all(b):
            assert (p >= 0) == (b >= P.NORMAL)
            if b != P.FETCH:
                assert P.band_of(p) == b


def test_long_interactive_upload_regression():
    # was 100 + 0 - 150 = -50: offline, and below benchmark chunk 0 once idx > 200
    assert P.chunk_priority(P.INTERACTIVE, 150) > 0
    assert P.chunk_priority(P.INTERACTIVE, 5000) > P.chunk_priority(P.BENCHMARK, 0)


def test_reserved_worker_takes_tail_of_long_interactive_upload(engine):
    with engine.begin() as conn:
        for key, pri in (
            ("bench0", P.chunk_priority(P.BENCHMARK, 0)),
            ("tail", P.chunk_priority(P.INTERACTIVE, 150)),
        ):
            q.enqueue_sync(conn, "noop", {"k": key}, idempotency_key=f"{key}-{uuid.uuid4()}", priority=pri)
    with engine.begin() as conn:
        first = q.lease(conn, "reserved", ["cpu"], min_priority=0)
        second = q.lease(conn, "reserved", ["cpu"], min_priority=0)
        offline = conn.execute(text("select count(*) from jobs where priority < 0")).scalar()
    assert first["payload"]["k"] == "tail" and second is None and offline == 1
