# Search and ingestion benchmarks

The retrieval and systems experiments use separate libraries. The [aggregate results and SQL plans](../eval/results/systems/) cover the systems runs. The [sample library](../demo/README.md) supports a smaller functional demonstration.

## Retrieval and localization

A historical end-to-end comparison searched 479 indexed videos, including QVHighlights clips and human-set distractors. Both arms used weighted fusion. The later arm enabled dense-frame retrieval at weight 0.8, switched from fixed segments to peak-based localization and disabled the cross-encoder reranker. Review the [aggregate extract from the original experiment artifacts](../eval/results/retrieval/summary.json).

| Cohort | Queries | Top-1 recall at IoU ≥ 0.5 | mAP | p50 / p95 |
|---|---:|---:|---:|---|
| Original evaluation | 134 | 6.7% → 28.4% | 0.021 → 0.172 | 379.8 / 761.7 → 193.9 / 301.9 ms |
| Source-disjoint reanalysis | 106 | 6.6% → 28.3% | 0.021 → 0.168 | — |

Twenty-eight original evaluation queries came from source videos that also appeared in development. The post-hoc reanalysis removed those queries from scoring and kept the original predictions and search library. Its recall gain is descriptive. The original timing includes removal of the cross-encoder and cannot isolate the cost of the localizer. These measurements predate the current UI and [seven-video demonstration](../demo/field-notes.md). The source corpora and per-query artifacts are excluded. The [localizer and parity tests](../backend/tests/test_localize.py) document the evaluated peak-span method.

## Setup and baseline profile

The local Mac was a Mac15,6 with 11 CPU cores and 18 GiB unified memory. Query encoders and the image benchmark used MPS. PostgreSQL ran in Docker with pgvector 0.8.1. Before the ingestion smoke test, the library contained 974 video rows, 26,359 segments and 267,909 dense vectors. Benchmarks ran sequentially with ordinary ingestion workers stopped. The HTTP driver used 24 to 60 requests per arm depending on the test, a fixed shuffled query order from the retired QVHighlights v2 evaluation, and a warm API. The fixed-rate runs counted latency from the scheduled arrival. Throughput uses the whole elapsed window including drain, so a short overloaded run can deliver less than the offered arrival rate. Only successful requests enter the success-latency percentiles.

At one client, the original API returned roughly 4.5–4.6 searches per second and candidate-stage p95 was 170–200 ms. At 32 closed-loop clients, candidate p95 reached 2.28–2.29 s and the combined encoder stage reached 1.27–2.96 s. Successful throughput was 6.9–8.4 searches per second, below the observed 8.5–9.1 at 12 clients. The use of HTTP health probes helped confirm that overload affected unrelated request latency too. These figures describe a single process, machine and corpus.

Historical worker telemetry established what the ingestion pipeline was spending time on:

| Historical timing sample | Count | p50 | p95 |
|---|---:|---:|---:|
| Index chunk | 4,886 | 14.59 s | 38.93 s |
| Whisper call | 4,882 | 10.10 s | 34.85 s |
| SigLIP image batch call | 7,929 | 0.43 s | 1.28 s |
| RapidOCR call | 70,857 | 0.15 s | 0.44 s |

These are unpaired observations across past videos, settings and runs. In particular OCR is measured per invocation, so its count and durations cannot be compared directly with whole chunks. A separate image-only benchmark encoded 60 frames from one lecture on MPS with three repetitions per setting. Throughput was 56.2, 67.7, 71.7, 74.9 and 75.5 frames/s at batch sizes 1, 4, 8, 16 and 32. All maximum absolute embedding differences from batch 16 were below 2e-7 on that input. Batch 16 captured almost all of the gain. The test excludes decode, model startup, cross-video batching and simultaneous inference, so it does not establish ingestion throughput or accelerator memory headroom.

## Concurrent search and overload behavior

The search router admits up to six HTTP requests per API process, configurable through `SEARCH_MAX_INFLIGHT`. A rejected request gets HTTP 503 and `Retry-After: 1` before opening a query session or submitting inference. The limit applies to ordinary and experimental sequence queries on that router. In-process evaluation can continue calling the search service directly. Failed candidate fanout uses structured concurrency so siblings finish cancellation and release their database sessions before the request releases its slot.

| Offered requests/s | API | Accepted / offered, two runs | Successful requests/s | Successful p95 |
|---|---|---:|---:|---:|
| 6 | Baseline | 120/120 | 5.9–6.0 | 284–392 ms |
| 6 | Six slots | 120/120 | 5.9–6.0 | 272–277 ms |
| 15 | Baseline | 120/120 | 10.3–10.9 | 1,692–1,991 ms |
| 15 | Six slots | 93/120 | 10.6–10.7 | 620–658 ms |

At 15 offered requests/s, rejected p95 was 37–115 ms. The roughly threefold improvement in successful p95 came with an explicit 22.5% rejection rate. At 32 closed-loop clients, each capped run accepted only 10/40 requests. That test stresses burst handling. Health p95 at 15 offered requests/s ranged from 51–64 ms before and 30–55 ms after. A sequential parity check compared ordered segment IDs, spans and scores for 24 queries against the same database. All 24 top-ten lists matched.

Prometheus exposes `scenepeek_search_active`, `scenepeek_search_rejected_total`, and search-stage `encode_queue` and `encode_compute` latency. At 15 offered requests/s, admitted requests' encoding queue p95 was 43–54 ms, compute p95 was 89–94 ms, and candidate p95 was 473–478 ms. The observed throughput knee guided the default of six. The limit applies per process. Adding replicas can still saturate the shared database.

![Successful p95 latency and HTTP 503 share at 15 offered requests per second](screenshots/overload.svg)

## Dense-vector tradeoff

A PostgreSQL session-local copy of the 267,909 real index rows isolated the HNSW experiment from the serving schema. Twenty-four cached development query embeddings searched the full collection, a 63,604-row scope and a 2,211-row scope. Recall is frame-ID overlap with exact top 600, so identity substitutions at tied distances count as misses. This comparison stops before ranking videos or localizing moments.

| Scope | Temp-table exact p50 | HNSW available, ef_search 600 p50 | Top-600 overlap | Observed access path |
|---|---:|---:|---:|---|
| Full, 267,909 rows | 220.8 ms | 11.8 ms | 87.0% | HNSW |
| Medium, 63,604 rows | 66.4 ms | 55.6 ms | 100% | Filtered iterative HNSW |
| Small, 2,211 rows | 2.4 ms | 1.7 ms | 100% | Video filter index and exact sort |

The full-scope overlap was 69.0% at ef_search 80 and 74.1% at 240. The index took about 47 s to build serially and used 517 MiB alongside a 523 MiB heap. The full-scope latency ratio is measured against a serial temporary table on the same session. The existing live table can use parallel scans. A separate test on that table kept all 24 exact top-600 lists identical across parallelism settings. With eight clients, allowing one worker per gather produced 221 ms p95 versus 334 ms with two, while completing roughly 41–42 scans/s in both settings. At four clients, the p95 values were 112 ms and 135 ms. The experiment measured the top-frame scan before segment aggregation, at one host configuration, with a single pass per arm. No runtime parallelism policy or ANN index was promoted. The data justify a future end-to-end candidate recall and concurrency test before either change.

## Ingestion failure handling

Whisper writes its checkpoint under the job ID and attempt number. After the object upload succeeds, a fenced PostgreSQL transaction publishes the checkpoint key on the chunk. No database lock is held during object storage I/O. A retry reads only the committed pointer, with a fallback to legacy checkpoints. A stale PUT can leave an unreferenced object under the video's prefix, where video deletion removes it. A crash between PUT and commit can require re-running ASR. A crash after publication allows a retry to reuse the transcript. Audio slices and dense frame scratch files live in invocation-local directories.

The reaper skips locked rows so an unrelated expired lease can be recovered while a worker is committing. A locked expired row can be recovered on a later sweep. In the fault-injection test, the first worker expires during its checkpoint upload. A new worker publishes a different transcript, the first worker's delayed PUT finishes, and a later read still returns the new worker's bytes. The test uses actual lease transactions in PostgreSQL and an injected object store. A separate test verifies that a retry skips Whisper when the checkpoint was published. Migration 0010 is additive and the suite tests the migration from an empty schema and a downgrade/upgrade round trip. All 637 backend tests passed. After applying migration 0010 locally, a 25-second synthetic upload became searchable in 9.96 seconds and ready in 10.01 seconds. Its one committed checkpoint was readable from the object store and contained nine words. This is a live integration check with a cold worker, without a paired ingestion-throughput claim.

## Evidence and reproduction

| Experiment | Driver | Recorded output |
|---|---|---|
| Fixed arrivals | [Load generator](../scripts/benchmark_search_load.py) | [Unbounded](../eval/results/systems/search_before_open.json) · [Six slots](../eval/results/systems/search_after_open.json) |
| Closed-loop clients | [Load generator](../scripts/benchmark_search_load.py) | [Unbounded](../eval/results/systems/search_before.json) · [Six slots](../eval/results/systems/search_after.json) |
| Ordered results | [Parity comparison](../scripts/check_search_parity.py) | [Counts](../eval/results/systems/search_parity.json) |
| Exact and approximate scans | [HNSW sweep](../scripts/benchmark_dense_index.py) · [Parallel scans](../scripts/benchmark_dense_parallel.py) | [SQL plans](../eval/results/systems/vector_scale.json) · [Parallelism](../eval/results/systems/dense_parallel.json) |
| Image batches | [Batch sweep](../scripts/benchmark_image_batches.py) | [Timing and numerical differences](../eval/results/systems/image_batches.json) |
| Ingestion | [Upload check](../scripts/benchmark_ingestion_checkpoint.py) | [Single upload](../eval/results/systems/ingestion_smoke.json) · [Historical telemetry](../eval/results/systems/ingestion_history.json) |

The fixed-rate driver used `--rates 6 15 --samples 60 --repetitions 2`, one warm API at a time and the same query order. Both vector experiments used cached query embeddings. The upload check used a synthetic clip and a running worker. The original library, evaluation queries, cached vectors and learned checkpoints are excluded, so exact replay requires additional data. Use the [local overload and recovery instructions](local-setup.md) to exercise these behaviors on the sample library.
