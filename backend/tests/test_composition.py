from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import Session

from scenepeek.api.routers import search as router
from scenepeek.core.db import get_session
from scenepeek.models import Frame, Segment, Utterance, Video, VideoChunk
from scenepeek.search import composition
from scenepeek.search.phrase_evidence import phrase_hits
from scenepeek.search.service import ResultHit, SearchOptions, SearchResult


def proposal(video, start, end):
    return ResultHit(
        Segment(id=uuid4(), text="spoken evidence", ocr_text="visible evidence"),
        video,
        start,
        end,
        1.0,
    )


def test_only_pairs_same_video_with_inclusive_gap_and_no_overlap():
    video, other = Video(id=uuid4()), Video(id=uuid4())
    first = proposal(video, 0, 3)
    second = proposal(video, 5, 8)
    matches = composition.match_sequences(
        [first], [proposal(other, 5, 8), proposal(video, 2, 4), second], 2, 2
    )
    assert len(matches) == 1
    assert matches[0].second is second
    assert matches[0].gap_s == 2


def test_reverse_veto_rejects_weaker_legal_sequence():
    video = Video(id=uuid4())
    first = [proposal(video, 4, 6), proposal(video, 0, 2)]
    second = [proposal(video, 2, 4), proposal(video, 6, 8)]
    assert composition.match_sequences(first, second, 0, 0) == []
    assert composition.match_sequences(first, second, 0, 0, reject_reverse=False)
    assert composition.match_sequences(second, first, 0, 0)


@pytest.mark.parametrize("repeat", [False, True])
def test_sequence_endpoint_returns_both_evidence_spans(monkeypatch, repeat):
    video = Video(id=uuid4(), title="Fixture")
    first, second = proposal(video, 0, 3), proposal(video, 4, 7)
    calls = []

    async def search(session, query, opts):
        calls.append(query)
        assert opts.video_ids == [video.id]
        assert opts.limit == composition.ATOMIC_LIMIT
        hits = [first, second] if repeat else [first if query == "first" else second]
        return SearchResult(plan=None, hits=hits, timings_ms={}, total_candidates=len(hits))

    monkeypatch.setattr(composition, "search", search)
    app = FastAPI()
    app.include_router(router.router, prefix="/api/search")
    app.dependency_overrides[get_session] = lambda: None
    with TestClient(app) as client:
        body = {
            "first": "first",
            "second": "first" if repeat else "second",
            "max_gap_s": 1,
            "video_ids": [str(video.id)],
        }
        response = client.post("/api/search/sequence", json=body)
        assert response.status_code == 200
        match = response.json()["hits"][0]
        assert match["first"]["start_s"] == 0
        assert match["second"]["start_s"] == 4
        assert match["first"]["text"] == "spoken evidence"
        assert match["second"]["ocr_text"] == "visible evidence"
        assert client.post("/api/search/sequence", json={**body, "min_gap_s": 2}).status_code == 422
        assert client.post("/api/search/sequence", json={**body, "first": " "}).status_code == 422
        assert client.post("/api/search/sequence", json={**body, "video_ids": []}).status_code == 422
    assert calls == (["first"] if repeat else ["first", "second"])


@pytest.mark.asyncio
async def test_literal_evidence_uses_frame_and_word_timestamps(engine, test_db_url):
    with Session(engine) as session:
        video = Video(title="Literal fixture", original_key="fixture", status="ready", duration_s=20)
        session.add(video)
        session.flush()
        chunk = VideoChunk(video_id=video.id, index=0, start_s=0, end_s=20, status="done")
        session.add(chunk)
        session.flush()
        segment = Segment(
            video_id=video.id,
            chunk_id=chunk.id,
            index=0,
            start_s=0,
            end_s=20,
            text="Look over there, silver pier today.",
            ocr_text="Copper Lighthouse",
        )
        session.add(segment)
        session.flush()
        session.add(
            Frame(
                video_id=video.id,
                segment_id=segment.id,
                t_s=4,
                image_key="fixture.jpg",
                ocr_text="Copper Lighthouse",
            )
        )
        session.add(
            Utterance(
                video_id=video.id,
                chunk_id=chunk.id,
                start_s=6,
                end_s=11,
                text=segment.text,
                words=[{"w": "silver", "s": 8, "e": 8.4}, {"w": "pier", "s": 8.4, "e": 9}],
            )
        )
        video_id = video.id
        session.commit()

    async_engine = create_async_engine(test_db_url.replace("+psycopg", "+asyncpg"))
    try:
        async with AsyncSession(async_engine) as session:
            opts = SearchOptions(video_ids=[video_id])
            hits, _ = await composition.search_sequence(
                session, "copper lighthouse", "silver pier", 3, 3, opts, "ocr", "speech"
            )
            assert len(hits) == 1
            hit = hits[0]
            assert (hit.first.start_s, hit.first.end_s, hit.second.start_s, hit.second.end_s) == (
                4,
                5,
                8,
                9,
            )
            assert hit.first.segment.keyframe_key == "fixture.jpg"
            assert not await phrase_hits(session, "silver pier", "ocr", [video_id], 20)
            assert not await phrase_hits(session, "silver piers", "speech", [video_id], 20)
    finally:
        await async_engine.dispose()


def test_ocr_support_stops_at_a_nonmatch_and_a_sampling_gap():
    from scenepeek.search.refinement import supported_runs

    assert supported_runs([(0.3, True), (1.3, True), (2.3, True)]) == [(0.3, 1.3, 2.3)]
    assert supported_runs([(0, True), (1, True), (2, False), (3, True), (5, True)]) == [
        (0, 1),
        (3,),
        (5,),
    ]


@pytest.mark.asyncio
async def test_selective_refinement_recovers_supported_pair_without_semantic_fallback(monkeypatch):
    from dataclasses import replace

    from scenepeek.search.refinement import RefinementStats
    from scenepeek.search.service import Observation

    video = Video(id=uuid4(), web_key="local.mp4")
    first = replace(proposal(video, 0, 1), observation=Observation("ocr_frame", 0, 0, (0,)))
    second = replace(proposal(video, 13, 14), observation=Observation("speech_words", 13, 14))

    async def retrieve(session, query, source, video_ids, limit):
        return [first if source == "ocr" else second]

    def refine(anchor, phrase, stats):
        assert anchor is first
        stats.windows += 1
        stats.frames += 12
        return [replace(first, end_s=11, observation=Observation("ocr_resampled", 0, 11))]

    monkeypatch.setattr(composition, "phrase_hits", retrieve)
    monkeypatch.setattr(composition, "refine_ocr", refine)
    opts = SearchOptions()
    baseline, _ = await composition.search_sequence(None, "a", "b", 0, 8, opts, "ocr", "speech")
    assert baseline == []
    stats = RefinementStats()
    hits, _ = await composition.search_sequence(
        None, "a", "b", 0, 8, opts, "ocr", "speech", require_evidence=True, refinement=stats
    )
    assert hits[0].gap_s == 2
    assert (stats.windows, stats.frames) == (1, 12)


def test_speech_proposals_keep_repeated_phrases_and_label_utterance_fallback():
    from scenepeek.search.phrase_evidence import speech_occurrences

    utterance = Utterance(
        start_s=2,
        end_s=8,
        text="go now and go now",
        words=[
            {"w": word, "s": start, "e": start + 0.25}
            for word, start in zip(("go", "now", "and", "go", "now"), range(3, 8), strict=True)
        ],
    )
    assert [(a, b, ev.kind) for a, b, ev in speech_occurrences(utterance, ["go", "now"])] == [
        (3, 4.25, "speech_words"),
        (6, 7.25, "speech_words"),
    ]
    utterance.words = None
    assert [(a, b, ev.kind) for a, b, ev in speech_occurrences(utterance, ["go", "now"])] == [
        (2, 8, "speech_utterance"),
    ]
