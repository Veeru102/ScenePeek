from dataclasses import asdict

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from scenepeek.api.schemas import (
    SearchHit,
    SearchRequest,
    SearchResponse,
    SearchVideo,
    SequenceHit,
    SequenceObservation,
    SequenceRequest,
    SequenceResponse,
)
from scenepeek.api.search_admission import admission
from scenepeek.core import storage
from scenepeek.core.db import get_session
from scenepeek.search.composition import ATOMIC_LIMIT, search_sequence
from scenepeek.search.config import LANES, SearchConfig
from scenepeek.search.refinement import RefinementStats
from scenepeek.search.service import ResultHit, SearchOptions, highlight, search

router = APIRouter(dependencies=[Depends(admission.slot)])


@router.post("", response_model=SearchResponse)
async def search_endpoint(body: SearchRequest, s: AsyncSession = Depends(get_session)):
    transcript_only = body.mode == "transcript"
    weights = body.weights.model_dump() if body.weights else None
    if transcript_only:
        weights = {lane: 1.0 if lane in {"text", "lexical"} else 0.0 for lane in LANES}
    opts = SearchOptions(
        video_ids=body.video_ids,
        limit=body.limit,
        weights=weights,
        rerank=False if transcript_only else body.rerank,
        include_visual_trace=body.include_visual_trace and not transcript_only,
        config=SearchConfig.from_settings().with_overrides({"localizer": "segment"})
        if transcript_only
        else None,
        fusion=body.fusion,
        router=body.router,
    )
    res = await search(s, body.q, opts)
    terms = res.plan.lexical_terms + res.plan.exact_phrases
    return SearchResponse(
        query=body.q,
        visual_traces=res.visual_traces,
        plan=res.plan.to_dict(),
        hits=[_search_hit(h, terms) for h in res.hits],
        timings_ms=res.timings_ms,
        total_candidates=res.total_candidates,
        lane_sizes=res.lane_sizes,
    )


def _search_hit(h: ResultHit, terms: list[str]) -> SearchHit:
    v = h.video
    return SearchHit(
        segment_id=h.segment.id,
        video=SearchVideo(
            id=v.id,
            title=v.title,
            duration_s=v.duration_s,
            poster_url=storage.presigned_get(v.poster_key) if v.poster_key else None,
            playback_url=storage.presigned_get(v.web_key) if v.web_key else None,
        ),
        start_s=h.start_s,
        end_s=h.end_s,
        score=h.score,
        signals=h.signals,
        text=h.segment.text,
        snippet_html=highlight(h.segment.text, terms),
        ocr_text=h.segment.ocr_text,
        caption_text=h.segment.caption_text or "",
        keyframe_url=storage.presigned_get(h.segment.keyframe_key) if h.segment.keyframe_key else None,
    )


@router.post("/sequence", response_model=SequenceResponse)
async def sequence_endpoint(body: SequenceRequest, s: AsyncSession = Depends(get_session)):
    refinement = RefinementStats() if body.refine_ocr else None
    matches, timings = await search_sequence(
        s,
        body.first,
        body.second,
        body.min_gap_s,
        body.max_gap_s,
        SearchOptions(video_ids=body.video_ids, limit=ATOMIC_LIMIT),
        first_source=body.first_source,
        second_source=body.second_source,
        require_evidence=body.require_evidence,
        refinement=refinement,
    )
    return SequenceResponse(
        hits=[
            SequenceHit(
                first=_search_hit(match.first, []),
                second=_search_hit(match.second, []),
                gap_s=match.gap_s,
                score=match.score,
                first_observation=SequenceObservation(**asdict(match.first.observation))
                if match.first.observation
                else None,
                second_observation=SequenceObservation(**asdict(match.second.observation))
                if match.second.observation
                else None,
            )
            for match in matches[: body.limit]
        ],
        timings_ms=timings,
        status="matched" if matches else "abstained" if body.require_evidence else "no_match",
        refinement=asdict(refinement) if refinement is not None else None,
    )
