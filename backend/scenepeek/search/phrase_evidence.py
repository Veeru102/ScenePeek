"""Literal event proposals backed by indexed OCR frames or transcript utterances."""

import re
from typing import Literal

from sqlalchemy import cast, func, select
from sqlalchemy.dialects.postgresql import REGCONFIG
from sqlalchemy.ext.asyncio import AsyncSession

from scenepeek.models import Frame, Segment, Utterance, Video
from scenepeek.search.service import Observation, ResultHit

EvidenceSource = Literal["speech", "ocr"]
_TOKEN = re.compile(r"[^\W_]+", re.UNICODE)
_SEGMENT_LIMIT = 200


def phrase_tokens(value: str) -> list[str]:
    return _TOKEN.findall(value.casefold())


def contains_phrase(value: str, tokens: list[str]) -> bool:
    if not tokens:
        return False
    words = phrase_tokens(value)
    return any(words[i : i + len(tokens)] == tokens for i in range(len(words) - len(tokens) + 1))


async def phrase_hits(
    session: AsyncSession, phrase: str, source: EvidenceSource, video_ids: list | None, limit: int
) -> list[ResultHit]:
    tokens = phrase_tokens(phrase)
    if not tokens:
        return []
    # Use the existing GIN index to find a bounded set of possible supporting segments.
    language = "english" if source == "speech" else "simple"
    tsv = Segment.text_tsv if source == "speech" else Segment.ocr_tsv
    query = func.phraseto_tsquery(cast(language, REGCONFIG), " ".join(tokens))
    segments = select(Segment.id).where(tsv.op("@@")(query))
    if video_ids is not None:
        segments = segments.where(Segment.video_id.in_(video_ids))
    segments = segments.order_by(
        func.ts_rank_cd(tsv, query).desc(), Segment.video_id, Segment.start_s, Segment.id
    ).limit(_SEGMENT_LIMIT)
    if source == "ocr":
        evidence = Frame
        join = Frame.segment_id == Segment.id
        timestamp = Frame.t_s
    else:
        evidence = Utterance
        join = (
            (Utterance.video_id == Segment.video_id)
            & (Utterance.start_s < Segment.end_s)
            & (Utterance.end_s > Segment.start_s)
        )
        timestamp = Utterance.start_s
    rows = await session.execute(
        select(Segment, Video, evidence)
        .join(Video, Video.id == Segment.video_id)
        .join(evidence, join)
        .where(Segment.id.in_(segments))
        .order_by(Video.id, timestamp, evidence.id, Segment.id)
    )
    by_video = {}
    seen = set()
    for segment, video, observed in rows:
        observed_text = observed.ocr_text if source == "ocr" else observed.text
        if observed.id in seen or not contains_phrase(observed_text, tokens):
            continue
        seen.add(observed.id)
        if source == "ocr":
            start = observed.t_s
            end = min(start + 1, video.duration_s) if video.duration_s is not None else start + 1
            segment_view = Segment(
                id=segment.id, text="", ocr_text=observed_text, keyframe_key=observed.image_key
            )
            proposals = [(start, end, Observation("ocr_frame", start, start, (start,)))]
        else:
            segment_view = Segment(id=segment.id, text=observed_text, ocr_text="")
            proposals = speech_occurrences(observed, tokens)
        for start, end, observation in proposals:
            by_video.setdefault(video.id, []).append(
                ResultHit(segment_view, video, start, end, 1.0, {"literal": 1.0}, observation)
            )
    # Round-robin keeps repeated occurrences in one video from consuming the entire budget.
    return [
        hits[i]
        for i in range(max(map(len, by_video.values()), default=0))
        for hits in by_video.values()
        if i < len(hits)
    ][:limit]


def speech_occurrences(utterance: Utterance, tokens: list[str]) -> list[tuple[float, float, Observation]]:
    timed = [
        (token, word["s"], word["e"])
        for word in (utterance.words or [])
        if isinstance(word, dict)
        and isinstance(word.get("w"), str)
        and isinstance(word.get("s"), (float, int))
        and isinstance(word.get("e"), (float, int))
        for token in phrase_tokens(word["w"])
    ]
    proposals = []
    for i in range(len(timed) - len(tokens) + 1):
        if [word[0] for word in timed[i : i + len(tokens)]] == tokens:
            start, end = timed[i][1], timed[i + len(tokens) - 1][2]
            if utterance.start_s <= start < end <= utterance.end_s + 0.01:
                proposals.append((start, end, Observation("speech_words", start, end)))
    if not proposals:
        start, end = utterance.start_s, utterance.end_s
        proposals.append((start, end, Observation("speech_utterance", start, end)))
    return proposals
