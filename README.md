# ScenePeek

ScenePeek indexes a video library by speech, on-screen text, and visual similarity. A query returns ranked time intervals and opens playback at the selected timestamp.

![Five searches find a lava fountain, rocket launch, deep-sea octopus, robotic arm, and illuminated fountains. The last result shows the interactive relevance timeline.](docs/screenshots/scene-reel.webp)

The reel shows five queries on a local library. Each plays from the top result's returned timestamp. The graph shows actual frame scores and the estimated interval. [Queries, results, and footage credits](demo/scene-reel.md)

## Architecture

```mermaid
flowchart LR
    B["React client"] --> A["FastAPI"]
    B <-->|"Signed uploads and playback"| S[("SeaweedFS")]
    A --> E["Local query encoders"]
    A --> P[("PostgreSQL + pgvector")]
    P --> R["Fuse candidates and localize spans"]
    R --> A
    W["Ingestion workers"] -->|"Lease jobs and publish index rows"| P
    W <-->|"Media and transcript checkpoints"| S
```

- **Ingestion.** The browser uploads directly to S3-compatible storage. Workers probe and encode media, transcribe speech with Whisper, run OCR, and index transcript segments, keyframes, and one visual embedding per second. Each indexed chunk becomes searchable as its transaction commits. [Ingestion and worker recovery](docs/ingestion.md)
- **Retrieval.** PostgreSQL runs transcript embeddings, full-text search, OCR, keyframe similarity, and an exact dense-frame scan in parallel. Weighted fusion combines segment candidates. The localizer scores frames in shortlisted videos, smooths the similarity curve, and grows intervals around peaks. The UI exposes those scores alongside playback. [Retrieval and localization](docs/retrieval.md)
- **Concurrency.** The API admits six concurrent searches per process by default. Excess requests receive HTTP 503 with `Retry-After` before queuing for inference or opening a search session. Encoding runs on a dedicated thread, and candidate queries use independent sessions managed by an async task group. [Admission control and observability](docs/operations.md)
- **Fault tolerance.** Workers claim jobs with `FOR UPDATE SKIP LOCKED`. A heartbeat extends the lease, and expired jobs can be reclaimed. The publishing transaction locks the job row and verifies the worker and attempt. Transcript blobs use attempt-specific keys, so a delayed upload cannot overwrite the checkpoint a newer attempt committed. [Failure tests and retry semantics](docs/ingestion.md#recovery-tests)

## Run locally

The verified setup uses a native API and worker on Apple Silicon with PostgreSQL and SeaweedFS in Docker. Install Python 3.12, uv, Node 24, FFmpeg, and Docker Compose.

```sh
cp -n .env.example .env
make install
docker compose up -d --wait postgres s3
make migrate
```

Run `make api-dev`, `make worker`, and `make web-dev` in separate terminals. On an empty library, seed and check the five Scene Reel clips.

```sh
python3 scripts/seed_field_notes.py --manifest demo/scene-reel.json
python3 scripts/check_scene_reel.py
```

Open `http://localhost:5173/search` and try “a column of red lava against the black crater wall.” The first run fetches model weights and the reel seeder fetches source footage. The [bundled smoke demo](demo/README.md) uses checked-in media. Run the app on localhost. It has no authentication, and timestamp links require the same instance and library. [Setup, troubleshooting, and tests](docs/local-setup.md)

## Measurements

| Experiment | Result | Scope |
|---|---|---|
| Moment retrieval | Recall@1 at temporal IoU ≥ 0.5 rose from 6.6% to 28.3% | Post-hoc, source-disjoint reanalysis of 106 QVHighlights queries against 479 videos |
| Retrieval latency | p95 fell from 762 to 302 ms | Original 134-query comparison of two configurations. The later configuration also disabled the cross-encoder reranker. |
| Search admission | Successful p95 fell from 1.69–1.99 s to 0.62–0.66 s | 15 offered requests/s on one host with 974 videos. Both arms completed about 10–11 searches/s. The six-slot arm rejected 27/120 requests with HTTP 503. |
| Dense vector scan | Exact p50 was 220.8 ms and HNSW p50 was 11.8 ms | Isolated scan of 267,909 frame vectors. HNSW recovered 87% of the exact top 600 frame IDs and added 517 MiB. Serving still uses the exact dense lane. |

The seven-video Field Notes demo separately compares transcript-only and multimodal search. Its four selected examples illustrate the effect of visual evidence. [Demo comparison](demo/field-notes.md)

[Benchmark methods, recorded outputs, and SQL plans](docs/benchmarks.md) · [MIT license](LICENSE) · [Media, model, and dataset attribution](docs/attribution.md)
