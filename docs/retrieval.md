# Retrieval and localization

## Candidate generation

The [planner](../backend/scenepeek/search/planner.py) produces text, visual, and OCR queries and chooses lane weights. The [search service](../backend/scenepeek/search/service.py) encodes the query using BGE and SigLIP, then runs the enabled [candidate queries](../backend/scenepeek/search/candidates.py) against PostgreSQL.

| Lane | Indexed evidence | Query |
|---|---|---|
| Transcript embeddings | BGE vectors per segment | Cosine similarity |
| Transcript keywords | Transcript text | PostgreSQL full-text ranking |
| On-screen text | OCR observations per segment | Full-text and trigram search |
| Keyframes | SigLIP vectors per selected frame | Cosine similarity, with pgvector HNSW available |
| Dense frames | SigLIP `halfvec` rows at about one frame per second | Exact nearest-frame scan mapped back to segments |

[Weighted fusion](../backend/scenepeek/search/fusion.py) min-max normalizes candidate scores per lane and combines their weighted contributions at the segment level. The score is relative to the candidates in the current query. The UI keeps rank order and exposes signals without presenting them as confidence probabilities.

## Temporal localization

The [localizer](../backend/scenepeek/search/localize.py) scores the stored frames in shortlisted videos and smooths the similarity curve with a Gaussian kernel. It expands each peak to a threshold relative to the median, scores intervals by the mean similarity inside versus outside the span, and suppresses heavily overlapping intervals. It falls back to retrieved segments for videos without dense frames. The response can include the raw cosine trace for the selected video.

These intervals identify regions with relevant frames. They can cover multiple actions, and the measured scores do not establish causality or event order. Transcript and OCR shown in the player come from the overlapping segment and may extend outside the estimated interval.

Transcript-only mode runs both transcript lanes and ranks the indexed segments without visual retrieval, OCR, or dense localization. Learned reranking, motion features, and two-event search are experimental and separate from the default path.

[Retrieval evaluation and exact-versus-HNSW comparison](benchmarks.md)
