# ScenePeek

ScenePeek searches a video library using transcripts, on-screen text, and visual similarity. Results link to a time span in the source video and show the nearby transcript and OCR text.

![Search results, timestamped playback, and the optional retrieval trace](docs/screenshots/release-search.jpg)

[78-second walkthrough](docs/release-walkthrough.mp4) · [Setup and reproduction](docs/RELEASE.md) · [Publication review](docs/PUBLICATION.md)

## Run locally

On Apple Silicon, run the API and worker on the host and use Docker for PostgreSQL and object storage. Install Python 3.12, uv, Node 24, FFmpeg, and Docker Compose. The first run downloads dependencies and model weights.

```sh
cp -n .env.example .env
make install
docker compose up -d --wait postgres s3
make migrate
```

In separate terminals, run `make api-dev`, `make worker`, and `make web-dev`. Then run `make seed-demo` and open **http://localhost:5173/search**.

Try **“slide titled B+ Tree Leaf Nodes”**. Select a result to play from the match. **Engineering → Retrieval trace** shows candidate counts, stage timings, and encoder queue wait. The bundled slides are silent. Upload a video you have permission to use to try transcript search.

**Docker status:** PostgreSQL and object storage were verified with the native API and worker. The full Linux ARM64 stack built, but its worker image failed package integrity checks during a clean-start test. Use the native setup above. [Setup notes and Docker details](docs/RELEASE.md)

## How it works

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

Search retrieves candidates in parallel from transcript, visual, and OCR indexes. The ranker combines the lanes, then uses per-second frame scores to estimate a span within each shortlisted video. The transcript and OCR accompanying a hit come from nearby indexed evidence.

Workers lease chunk jobs in PostgreSQL. Completed chunks become searchable as they commit. A worker uploads its transcript to an attempt-specific object key, then publishes the pointer in a database transaction that checks the lease. A retry can reuse a published transcript, and a delayed upload cannot overwrite the selected checkpoint.

The API admits six concurrent searches per process by default. Requests above that limit receive HTTP 503 with `Retry-After` before entering the shared inference queue or acquiring a query session.

## Measurements

At **15 offered requests/s** on one host, successful throughput was roughly **10–11 searches/s** in both configurations. Each configuration ran twice for 60 requests per run.

| Configuration | Successful p95 | HTTP 503 |
|---|---:|---:|
| Unbounded | 1.69–1.99 s | 0/120 |
| Six admitted searches | 0.62–0.66 s | 27/120 (22.5%) |

![Successful p95 latency and HTTP 503 share for the same offered load](docs/screenshots/overload.svg)

An **isolated index experiment** on 267,909 vectors measured **221 ms exact versus 12 ms HNSW p50**, relative to a serial temporary-table scan. HNSW returned **87%** of the exact top 600 frame IDs and used **517 MiB** of additional index storage. The default dense lane uses exact search. The experiment measures frame overlap on one snapshot. End-to-end quality and latency would require a serving comparison. [Benchmark methods, raw results, and query plans](docs/PHASE6_REPORT.md)

The learned ranker and two-event search are experimental. The repository snapshot excludes evaluation corpora, per-query excerpts, and learned checkpoints. The [asset and release notes](docs/PUBLICATION.md) describe what is included and which verification steps remain.
