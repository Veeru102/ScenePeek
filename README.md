# ScenePeek

**Describe a scene. Find the moment. Jump straight to it.**

ScenePeek searches inside a video library using frames, speech and on-screen text. It returns timestamped intervals you can play, inspect or share.

[Run locally](#run-locally) · [Exact queries and footage credits](demo/scene-reel.md) · [Benchmarks](#measurements)

![Five real searches jump to lava fountaining at Kīlauea, a night rocket launch, a deep-sea octopus, a robotic arm in orbit, and fountains in Washington, D.C. The reel ends with a scrub through the actual relevance timeline.](docs/screenshots/scene-reel.webp)

The silent reel shows the first result of each search playing from its returned timestamp. The relevance timeline at the end displays the frame scores behind the D.C. result. [Queries and observed spans](demo/scene-reel.md)

## Engineering decisions

- **Separate retrieval from localization.** The [search service](backend/scenepeek/search/service.py) runs [PostgreSQL queries](backend/scenepeek/search/candidates.py) in parallel for transcript, OCR and visual matches. The [localizer](backend/scenepeek/search/localize.py) smooths frame scores within shortlisted videos, grows intervals around peaks and suppresses overlapping predictions. Nearby text may extend outside a predicted interval.
- **Bound inference under load.** At 15 requests/s on one Mac, [six concurrent searches](backend/scenepeek/api/search_admission.py) reduced successful p95 from **1.69–1.99 s to 0.62–0.66 s**. The tradeoff was **27/120 requests rejected** with HTTP 503. Both configurations completed about 10–11 searches/s.
- **Protect retries from stale workers.** [Workers](backend/scenepeek/jobs/queue.py) upload transcripts under attempt-specific keys. A transaction checks the lease before updating the checkpoint pointer. [Failure tests](backend/tests/test_fencing.py) show that a late upload cannot replace the winning transcript.

## Measurements

**Transcript-only comparison.** On the separate seven-video Field Notes library, the multimodal configuration found the reviewed moment first on four selected queries. Transcript-only search, using both BGE transcript embeddings and PostgreSQL full-text search, missed all four at rank one. For the locomotive query it ranked Apollo recovery footage first, while multimodal search found the steam at 1:18. [Queries, both sets of ranks and the comparison recording](demo/field-notes.md)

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

In separate terminals, run `make api-dev`, `make worker` and `make web-dev`. With an empty local library, download and index the five Scene Reel clips.

```sh
python3 scripts/seed_field_notes.py --manifest demo/scene-reel.json
python3 scripts/check_scene_reel.py
```

Open [Search](http://localhost:5173/search) and try **a column of red lava against the black crater wall**. Click the relevance timeline to seek within the result. For the transcript-only comparison, use the [separate Field Notes collection](demo/field-notes.md). The [bundled smoke test](demo/README.md) needs no footage downloads.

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
