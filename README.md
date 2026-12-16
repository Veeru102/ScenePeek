# ScenePeek

**Search for a moment inside a video library.** ScenePeek combines transcript, on-screen text and visual candidates in PostgreSQL, then uses per-second SigLIP scores to locate and play a matching interval.

[Run locally](#run-locally) · [Reproduce the demo](demo/field-notes.md) · [Load tests on 974 videos](docs/benchmarks.md#concurrent-search-and-overload-behavior) · [pgvector plans](docs/benchmarks.md#dense-vector-tradeoff) · [Worker recovery](docs/local-setup.md#worker-recovery)

![A steam locomotive result at 1:18, the transcript-only Apollo result for the same query, an interactive relevance timeline, and two different moments in a city timelapse.](docs/screenshots/field-notes.webp)

“A plume of white steam covers the wheels as people stand by the tracks” finds the locomotive at **1:18–1:31**. Transcript-only search ranks Apollo recovery footage first for the same query. Scrub the frame-score timeline to inspect the interval, then find two distinct scenes in the same 2:20 city timelapse. The result rail keeps lower-ranked candidates visible. [Queries, results and footage credits](demo/field-notes.md)

## Engineering decisions

- **Separate retrieval from localization.** The [search service](backend/scenepeek/search/service.py) runs [PostgreSQL queries](backend/scenepeek/search/candidates.py) in parallel for transcript, OCR and visual matches. The [localizer](backend/scenepeek/search/localize.py) smooths frame scores within shortlisted videos, grows intervals around peaks and suppresses overlapping predictions. Nearby text may extend outside a predicted interval.
- **Bound inference under load.** At 15 requests/s on one Mac, [six concurrent searches](backend/scenepeek/api/search_admission.py) reduced successful p95 from **1.69–1.99 s to 0.62–0.66 s**. The tradeoff was **27/120 requests rejected** with HTTP 503. Both configurations completed about 10–11 searches/s.
- **Protect retries from stale workers.** [Workers](backend/scenepeek/jobs/queue.py) upload transcripts under attempt-specific keys. A transaction checks the lease before updating the checkpoint pointer. [Failure tests](backend/tests/test_fencing.py) show that a late upload cannot replace the winning transcript.

## Measurements

In a historical search comparison across a **479-video library**, adding dense frame retrieval and localization as part of a ranking update raised top-1 recall at temporal IoU ≥ 0.5 from **6.6% to 28.3%** on 106 QVHighlights queries after removing source overlap with development. On the original 134-query run, p95 was **762 → 302 ms** for the full update, which also removed the default cross-encoder reranker. [Methods and source-overlap correction](docs/benchmarks.md#retrieval-and-localization)

The recorded runs used a warm API, idle ingestion workers and a separate library of **974 videos, 26,359 segments and 267,909 frame vectors**. Each load configuration ran twice with 60 requests per run. Latency starts at scheduled arrival and includes only successful requests. Throughput includes drain time.

| At 15 offered requests/s | Successful p95 | Successful requests/s | HTTP 503 |
|---|---:|---:|---:|
| Unbounded | 1,692–1,991 ms | 10.3–10.9 | 0/120 |
| Six slots per process | 620–658 ms | 10.6–10.7 | 27/120 (22.5%) |

**Why keep exact frame search?** In an isolated pgvector experiment, HNSW at `ef_search=600` took 11.8 ms p50 versus 220.8 ms for a serial exact scan. It recovered 87% of the exact top 600 frame IDs and added 517 MiB. The experiment measured frame overlap before segment aggregation. The effect on ranked moments remains untested.

[Methods and limitations](docs/benchmarks.md) · [Unbounded run](eval/results/phase6/search_before_open.json) · [Six-slot run](eval/results/phase6/search_after_open.json) · [SQL plans](eval/results/phase6/vector_scale.json)

## Run locally

On Apple Silicon, run the API and worker on the host and use Docker for PostgreSQL and object storage. Install Python 3.12, uv, Node 24, FFmpeg, and Docker Compose. The first run downloads dependencies and model weights.

```sh
cp -n .env.example .env
make install
docker compose up -d --wait postgres s3
make migrate
```

In separate terminals, run `make api-dev`, `make worker` and `make web-dev`. With an empty local library, download and index the seven clips.

```sh
python3 scripts/seed_field_notes.py
python3 scripts/check_field_notes.py
```

Open [Search](http://localhost:5173/search) and try **streams of headlights curve alongside dark water**. Switch to **Transcript only** to run BGE transcript embeddings and PostgreSQL full-text search without visual or OCR retrieval. The [bundled smoke test](demo/README.md) runs without the footage downloads.

**Limitations.** Keep this unauthenticated app on localhost. Timestamp links require the same instance and library. The full Linux ARM64 worker image failed package integrity checks. Native x86-64 remains unverified. [Setup and troubleshooting](docs/local-setup.md)

## Architecture

```mermaid
flowchart LR
    B["Browser"] --> A["FastAPI · admission control"]
    B <-->|"Presigned upload and playback"| S[("SeaweedFS · media")]
    A --> E["Local query encoders"]
    A --> P[("PostgreSQL · pgvector, full-text and jobs")]
    P --> L["Rank candidates and localize spans"]
    L --> A
    W["Workers · decode, transcribe, embed and OCR"] -->|"Lease and commit chunks"| P
    W -->|"Media and attempt-scoped checkpoints"| S
```

The browser uploads and plays media through signed URLs. Workers lease chunks from PostgreSQL and make each chunk searchable as it commits. The default search path uses local encoders. Learned scoring and two-event search are experimental.

[MIT license](LICENSE) · [Media, model and dataset terms](docs/attribution.md)
