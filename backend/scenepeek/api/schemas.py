import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator


class VideoCreate(BaseModel):
    filename: str
    content_type: str = "video/mp4"
    size_bytes: int | None = None
    title: str | None = None


class UploadTarget(BaseModel):
    video_id: uuid.UUID
    upload_url: str
    key: str


class ChunkOut(BaseModel):
    index: int
    start_s: float
    end_s: float
    status: str
    stage: str | None = None
    error: str | None = None


class VideoOut(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    error: str | None
    duration_s: float | None
    width: int | None
    height: int | None
    size_bytes: int | None
    chunk_count: int
    chunks_done: int
    chunks_failed: int
    progress: float = Field(description="0..1 fraction of chunks indexed")
    poster_url: str | None
    playback_url: str | None
    created_at: datetime
    upload_completed_at: datetime | None
    first_searchable_at: datetime | None
    completed_at: datetime | None
    topic_count: int = 0


class VideoDetail(VideoOut):
    chunks: list[ChunkOut]


class UtteranceOut(BaseModel):
    start_s: float
    end_s: float
    text: str
    words: list | None = None


class FrameOut(BaseModel):
    t_s: float
    url: str
    caption: str = ""


class TopicOut(BaseModel):
    index: int
    start_s: float
    end_s: float
    label: str
    keyphrases: list[str] | None = None


class SearchWeights(BaseModel):
    text: float | None = None
    lexical: float | None = None
    visual: float | None = None
    ocr: float | None = None
    caption: float | None = None
    temporal: float | None = None


class SearchRequest(BaseModel):
    mode: Literal["multimodal", "transcript"] = "multimodal"
    include_visual_trace: bool = False
    q: str = Field(min_length=1, max_length=500)
    video_ids: list[uuid.UUID] | None = None
    limit: int = Field(default=20, ge=1, le=100)
    weights: SearchWeights | None = None
    rerank: bool | None = None
    fusion: str | None = None
    router: str | None = None


class SearchVideo(BaseModel):
    id: uuid.UUID
    title: str
    duration_s: float | None
    poster_url: str | None
    playback_url: str | None


class SearchHit(BaseModel):
    segment_id: uuid.UUID
    video: SearchVideo
    start_s: float
    end_s: float
    score: float
    signals: dict[str, float]
    text: str
    snippet_html: str
    ocr_text: str
    caption_text: str = ""
    keyframe_url: str | None


class SearchResponse(BaseModel):
    visual_traces: dict[uuid.UUID, list[tuple[float, float]]] = Field(default_factory=dict)
    lane_sizes: dict[str, int] = Field(default_factory=dict)
    query: str
    plan: dict
    hits: list[SearchHit]
    timings_ms: dict[str, float]
    total_candidates: int


EventClause = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class SequenceRequest(BaseModel):
    first: EventClause
    second: EventClause
    first_source: Literal["speech", "ocr"] | None = None
    second_source: Literal["speech", "ocr"] | None = None
    refine_ocr: bool = False
    require_evidence: bool = False
    min_gap_s: float = Field(default=0, ge=0, le=3600)
    max_gap_s: float = Field(default=30, ge=0, le=3600)
    video_ids: list[uuid.UUID] | None = Field(default=None, min_length=1)
    limit: int = Field(default=10, ge=1, le=20)

    @model_validator(mode="after")
    def validate_gap(self):
        if self.require_evidence and (self.first_source is None or self.second_source is None):
            raise ValueError("require_evidence needs explicit sources for both clauses")
        if self.min_gap_s > self.max_gap_s:
            raise ValueError("min_gap_s must be at most max_gap_s")
        return self


class SequenceObservation(BaseModel):
    kind: str
    start_s: float
    end_s: float
    sample_times_s: tuple[float, ...]


class SequenceHit(BaseModel):
    first: SearchHit
    second: SearchHit
    gap_s: float
    score: float
    first_observation: SequenceObservation | None = None
    second_observation: SequenceObservation | None = None


class SequenceResponse(BaseModel):
    hits: list[SequenceHit]
    timings_ms: dict[str, float]
    status: Literal["matched", "abstained", "no_match"]
    refinement: dict[str, int] | None = None


class JobOut(BaseModel):
    id: uuid.UUID
    type: str
    queue: str
    status: str
    priority: int
    attempts: int
    max_attempts: int
    video_id: uuid.UUID | None
    payload: dict
    last_error: str | None
    locked_by: str | None
    run_after: datetime
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
