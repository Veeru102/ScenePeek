# ScenePeek

ScenePeek searches a video library using transcripts, on-screen text, and visual similarity. Results link to a time span in the source video and show the nearby transcript and OCR text.

![Search result with the matching phrase highlighted below the player. Mission Control image courtesy of NASA](docs/screenshots/release-search.jpg)

[Demo results and NASA credits](demo/README.md) · [Systems measurements](docs/PHASE6_REPORT.md) · [Setup notes](docs/RELEASE.md)

## Run locally

On Apple Silicon, run the API and worker on the host and use Docker for PostgreSQL and object storage. Install Python 3.12, uv, Node 24, FFmpeg, and Docker Compose. The first run downloads dependencies and model weights.

```sh
cp -n .env.example .env
make install
docker compose up -d --wait postgres s3
make migrate
```

In separate terminals, run `make api-dev`, `make worker`, and `make web-dev`. Then run `make seed-demo` and open **http://localhost:5173/search**.

Try **three parachutes in the sky**. The first result in the sample library opens at 0:40. Try **organize and measure the best of our energies and skills** to hear Kennedy in the same video, or **slide titled B+ Tree Leaf Nodes** for on-screen text. Open **Engineering** for candidate counts and stage timings.

Run `python3 scripts/check_demo.py` on the three-video library to check the top hits against known moments. [Observed spans, limitations and sources](demo/README.md) · [Recovery and overload demos](docs/RELEASE.md)

The app has no user authentication. Keep the services local. Timestamp links require access to the same library.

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

The [search service](backend/scenepeek/search/service.py) runs [candidate queries](backend/scenepeek/search/candidates.py) in parallel across transcript, visual and OCR indexes. After fusion, the [localizer](backend/scenepeek/search/localize.py) smooths per-second frame similarities, grows spans around peaks and suppresses overlapping predictions. Nearby transcript and OCR can extend beyond the span. A spoken phrase can identify the right video even when the visual peak misses the phrase.

Workers [lease chunk jobs in PostgreSQL](backend/scenepeek/jobs/queue.py). Completed chunks become searchable as they commit. A worker uploads its transcript to an attempt-specific object key, then publishes the pointer in a database transaction that checks the lease. A retry can reuse a published transcript, and a delayed upload cannot overwrite the selected checkpoint. [Failure tests](backend/tests/test_fencing.py) exercise that race with real database transactions and controlled storage.

The [API admission gate](backend/scenepeek/api/search_admission.py) admits six concurrent searches per process by default. Requests above that limit receive HTTP 503 with `Retry-After` before entering the shared inference queue or acquiring a query session.

## Recorded systems measurements

These runs used a warm API on one Mac with 974 video rows, 26,359 segments and 267,909 dense vectors. Ingest workers were stopped. The three-video demo exercises functionality separately.

At **15 offered requests/s**, successful throughput was roughly **10–11 searches/s** in both configurations. Each configuration ran twice for 60 requests per run.

| Configuration | Successful p95 | HTTP 503 |
|---|---:|---:|
| Unbounded | 1.69–1.99 s | 0/120 |
| Six admitted searches | 0.62–0.66 s | 27/120 (22.5%) |

![Successful p95 latency and HTTP 503 share for the same offered load](docs/screenshots/overload.svg)

An **isolated index experiment** on 267,909 vectors measured **221 ms exact versus 12 ms HNSW p50**, relative to a serial temporary-table scan. At `ef_search=600`, HNSW returned **87%** of the exact top 600 frame IDs and used **517 MiB** of additional index storage. The default dense lane uses exact search. The experiment measures frame overlap on one snapshot. End-to-end quality and latency would require a serving comparison. [Benchmark methods, raw results, and query plans](docs/PHASE6_REPORT.md)

The learned ranker and two-event search are experimental. The repository snapshot excludes evaluation corpora, per-query excerpts, and learned checkpoints. The [asset and release notes](docs/PUBLICATION.md) describe what is included and which verification steps remain.
