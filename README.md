# ScenePeek

**Search a video library by what you see, hear or read on screen.** ScenePeek combines transcript, OCR and visual search in PostgreSQL, then scores frames one second apart to find where to start playback.

[Run locally](#run-locally) · [Retrieval examples](demo/README.md) · [Load tests on 974 videos](docs/benchmarks.md#concurrent-search-and-overload-behavior) · [pgvector plans](docs/benchmarks.md#dense-vector-tradeoff) · [Worker recovery](docs/local-setup.md#worker-recovery)

![Visual search finds a lunar crater at 0:30 and parachutes at 0:40. A phrase from Kennedy’s speech opens the same video at 0:10 and the transcript follows playback.](docs/screenshots/scenepeek.gif)

The crater and parachutes appear **after the speech ends**. Searching for words from the speech jumps back to 0:10. This silent screen recording uses a three-video demo library with [NASA photographs and archival audio](demo/README.md#sources-and-edits).

## Engineering decisions

- **Separate retrieval from localization.** The [search service](backend/scenepeek/search/service.py) runs [PostgreSQL queries](backend/scenepeek/search/candidates.py) in parallel for transcript, OCR and visual matches. The [localizer](backend/scenepeek/search/localize.py) smooths frame scores within shortlisted videos, grows intervals around peaks and suppresses overlapping predictions. Nearby text may extend outside a predicted interval.
- **Bound inference under load.** At 15 requests/s on one Mac, [six concurrent searches](backend/scenepeek/api/search_admission.py) reduced successful p95 from **1.69–1.99 s to 0.62–0.66 s**. The tradeoff was **27/120 requests rejected** with HTTP 503. Both configurations completed about 10–11 searches/s.
- **Protect retries from stale workers.** [Workers](backend/scenepeek/jobs/queue.py) upload transcripts under attempt-specific keys. A transaction checks the lease before updating the checkpoint pointer. [Failure tests](backend/tests/test_fencing.py) show that a late upload cannot replace the winning transcript.

## Measurements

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

In separate terminals, run `make api-dev`, `make worker`, and `make web-dev`. Then run `make seed-demo` and open **http://localhost:5173/search**.

Try **three parachutes in the sky** and then **organize and measure the best of our energies and skills**. For OCR, try **slide titled B+ Tree Leaf Nodes**. Open **Engineering** to inspect candidate counts, encoder queue time and stage timings.

Run `python3 scripts/check_demo.py` against a library containing only the three seeded videos. The [four checks](demo/README.md) verify selected examples. They do not estimate accuracy on unseen videos.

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
