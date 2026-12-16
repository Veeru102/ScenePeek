"""Bounded two-event matching over atomic library search results."""

import asyncio
from collections import defaultdict
from dataclasses import dataclass
from itertools import product
from time import perf_counter

from sqlalchemy.ext.asyncio import AsyncSession

from scenepeek.search.phrase_evidence import EvidenceSource, phrase_hits
from scenepeek.search.refinement import RefinementStats, refine_ocr, shortlist_ocr
from scenepeek.search.service import ResultHit, SearchOptions, search

ATOMIC_LIMIT = 40


@dataclass(frozen=True)
class SequenceMatch:
    first: ResultHit
    second: ResultHit
    gap_s: float
    score: float


def match_sequences(
    first_hits: list[ResultHit],
    second_hits: list[ResultHit],
    min_gap_s: float,
    max_gap_s: float,
    *,
    ordered: bool = True,
    reject_reverse: bool = True,
) -> list[SequenceMatch]:
    """Return at most one match per video. The gap runs from the first end to the second start."""
    first_by_video = defaultdict(list)
    second_by_video = defaultdict(list)
    for hits, grouped in ((first_hits, first_by_video), (second_hits, second_by_video)):
        for rank, hit in enumerate(hits, 1):
            if hit.end_s > hit.start_s:
                grouped[hit.video.id].append((rank, hit))

    matches = []
    for video_id, first in first_by_video.items():
        best = None
        reverse_score = 0.0
        for (first_rank, left), (second_rank, right) in product(first, second_by_video[video_id]):
            # A harmonic mean of reciprocal ranks requires both clauses to rank well.
            score = 2 / (first_rank + second_rank)
            gap = right.start_s - left.end_s
            reverse_gap = left.start_s - right.end_s
            if min_gap_s <= reverse_gap <= max_gap_s:
                reverse_score = max(reverse_score, score)
            if ordered and not min_gap_s <= gap <= max_gap_s:
                continue
            if best is None or score > best.score:
                best = SequenceMatch(left, right, gap, score)
        if best is not None and (not ordered or not reject_reverse or best.score > reverse_score):
            matches.append(best)
    return sorted(matches, key=lambda match: (-match.score, str(match.first.video.id)))


async def search_sequence(
    session: AsyncSession,
    first: str,
    second: str,
    min_gap_s: float,
    max_gap_s: float,
    opts: SearchOptions,
    first_source: EvidenceSource | None = None,
    second_source: EvidenceSource | None = None,
    *,
    require_evidence: bool = False,
    refinement: RefinementStats | None = None,
) -> tuple[list[SequenceMatch], dict[str, float]]:
    start = perf_counter()

    async def retrieve(query, source):
        if source is not None:
            return await phrase_hits(session, query, source, opts.video_ids, opts.limit)
        return (await search(session, query, opts)).hits

    left = await retrieve(first, first_source)
    left_end = perf_counter()
    same_clause = first.casefold() == second.casefold() and first_source == second_source
    right = left if same_clause else await retrieve(second, second_source)
    right_end = perf_counter()

    def match(left, right):
        if require_evidence:
            supported = {"speech_words", "ocr_resampled"}
            left = [h for h in left if h.observation and h.observation.kind in supported]
            right = [h for h in right if h.observation and h.observation.kind in supported]
        return match_sequences(left, right, min_gap_s, max_gap_s, reject_reverse=not same_clause)

    matches = match(left, right)
    match_end = perf_counter()
    if not matches and refinement is not None:
        first_anchor = shortlist_ocr(left, right, max_gap_s, first=True) if first_source == "ocr" else None
        second_anchor = shortlist_ocr(right, left, max_gap_s, first=False) if second_source == "ocr" else None
        if first_anchor is not None:
            left = await asyncio.to_thread(refine_ocr, first_anchor, first, refinement) + left
        if same_clause:
            right = left
        elif second_anchor is not None:
            right = await asyncio.to_thread(refine_ocr, second_anchor, second, refinement) + right
        matches = match(left, right)
    end = perf_counter()
    return matches, {
        "first": (left_end - start) * 1000,
        "second": (right_end - left_end) * 1000,
        "match": (match_end - right_end) * 1000,
        "refine": (end - match_end) * 1000,
        "total": (end - start) * 1000,
    }
