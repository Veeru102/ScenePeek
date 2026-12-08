"""Priority bands. The lease query orders by priority DESC, so an interactive upload's first chunk
always beats a benchmark import, and a model backfill only runs when nothing else is waiting.

Every job of a band stays strictly inside (band - BAND_WIDTH/2, band + BAND_WIDTH/2): bands used to
be 100 apart with the chunk index subtracted directly, so chunk 150 of an interactive upload
(100 + 0 - 150 = -50) fell into offline territory: refused by reserved workers, charged to the
offline budget, and eventually ranked below benchmark work. `priority < 0` <=> offline still holds.
"""

BAND_WIDTH = 1_000_000

INTERACTIVE = 2 * BAND_WIDTH  # a person uploaded it and is waiting
NORMAL = BAND_WIDTH
BENCHMARK = -BAND_WIDTH  # dataset imports: bulk, nobody is watching
FETCH = BENCHMARK - BAND_WIDTH // 2  # downloading the next benchmark clip: below indexing those already here
BACKFILL = -2 * BAND_WIDTH  # re-encoding existing videos for a new model version

FIRST_CHUNK_BONUS = 50
MAX_SEQ = BAND_WIDTH // 4  # chunk offsets saturate here (250k chunks ~ 4,000 h of video)


def chunk_priority(band: int, index: int) -> int:
    """Earlier chunks first (search becomes useful sooner); the first chunk of interactive work gets
    an extra bump so time-to-first-searchable stays low under load."""
    bonus = FIRST_CHUNK_BONUS if (index == 0 and band >= NORMAL) else 0
    return band + bonus - min(index, MAX_SEQ)


def band_for_source(source: str) -> int:
    return INTERACTIVE if source == "upload" else BENCHMARK


def band_of(priority: int) -> int:
    """The band a job priority belongs to (nearest band centre)."""
    return round(priority / BAND_WIDTH) * BAND_WIDTH
