# ScenePeek

[![ci](https://github.com/Veeru102/ScenePeek/actions/workflows/ci.yml/badge.svg)](https://github.com/Veeru102/ScenePeek/actions/workflows/ci.yml)

**Find any moment in your videos with natural language.** ScenePeek indexes what was *said*, what was *shown*, and what was *on screen*, then answers queries like

- "where the professor explains B+ tree leaf nodes"
- "mentions latency while showing an architecture diagram"
- "the slide that lists the ACID properties"

with ranked, timestamp-level results you can play instantly.

![demo](docs/demo.gif)

<p align="center"><sub>Library with live indexing progress → multimodal query plan and per-modality match signals → topic timeline with search markers → system metrics</sub></p>

## What's inside

| | |
|---|---|
| **Multimodal indexing** | Whisper transcripts with word timings · SigLIP frame embeddings · **per-second SigLIP embeddings (`dense_frames`) for localisation** · **X-CLIP multi-frame (temporal) embeddings** · OCR of slides/on-screen text · BLIP keyframe captions · perceptual-hash keyframe selection |
| **Routed, multi-stage retrieval** | parse → **router** (fixed / heuristic / **learned**) → up to 7 parallel candidate lanes (dense text, FTS, keyframe-visual, **every-second visual**, temporal, OCR FTS + trigram, captions; a lane routed to 0 is skipped) → weighted min-max or RRF fusion → **per-second span localisation inside the top videos** (optional cross-encoder rerank, off by default). Held-out QVHighlights, 479-video library: top-1 moment R1@0.5 0.07 → 0.28, p50 380 → 194 ms (pre-registered). Every hit explains itself (per-lane scores in the UI). |
| **Benchmark-driven evaluation** | Dataset adapters (**QVHighlights**, the hand-written ScenePeek set, the auto-generated set) ingest through the *real* pipeline; every run is a recorded **experiment** (full search config + model versions + per-query rows in Postgres) with IoU metrics (R1@0.5/0.7, mAP) next to MRR/Recall, paired-bootstrap CIs and lane attribution |
| **Learned retrieval decisions** | A learned router trained from measured lane outcomes (not hand labels); **hard-negative mining** from recorded failures → reranker fine-tuning script; both compared against their baselines through the same experiment harness |
| **Versioned representations** | Every embedding / transcript / OCR row is tagged with the model that produced it; new encoder versions are backfilled *next to* the old ones (partial HNSW index per version) and A/B'd before anything is retired |
| **Async pipeline** | Postgres-backed job queue (`FOR UPDATE SKIP LOCKED`), heartbeats + reaper, DB-clock scheduling, exponential backoff, transcript checkpoints so retries skip ASR, **priority bands + an offline concurrency budget** so bulk benchmark imports never starve interactive uploads. A worker dying mid-job is covered by an automated chaos test. |
| **Incremental indexing** | 60-second chunks become searchable the moment they commit, so search starts before the whole video is indexed (time-to-first-segment for long videos is not yet measured: probe transcodes the whole file first) |
| **Semantic timeline** | Topic segmentation from embedding drift + slide-heading changes; labels from slide titles or KeyBERT-style keyphrases |
| **Observability & CI** | Prometheus metrics, Grafana dashboard, in-app System page; GitHub Actions runs ruff + pytest (real Postgres) + vitest + build |

Everything runs locally on free, open models. No hosted LLM or vision API is required (a local Ollama server is auto-detected and used for query decomposition and topic titles when present).

## Screens

| Search: "professor explains plan caching *while the slide says* invalidate on schema change" | Video detail: topic timeline, transcript, in-video search markers |
|---|---|
| ![search](docs/screenshots/search-player.jpg) | ![detail](docs/screenshots/video-search.jpg) |

## Architecture

```mermaid
flowchart LR
    B[Browser<br/>Vite + React] -->|REST| A[FastAPI api<br/>query encoders · fusion · rerank]
    B -->|presigned PUT / GET| M[(MinIO)]
    A --> P[(Postgres + pgvector<br/>segments · frames · jobs)]
    W[Worker ×N<br/>ffmpeg · Whisper · SigLIP · X-CLIP · OCR · BLIP] -->|lease / heartbeat| P
    W <--> M
    A -.->|/metrics| PR[Prometheus → Grafana]
    W -.->|/metrics| PR
```

**Processing** — `probe_video` (ffprobe, h264 web rendition, poster, audio, chunk plan) → per chunk: `extract_chunk` (1 fps sampling, phash scene-change keyframes, upload) → `index_chunk` (transcribe padded slice, snap ~10 s segments to utterance boundaries, batch-embed text + frames, OCR, caption keyframes, **one atomic commit**; the transcript is checkpointed to storage first) → `encode_temporal` (8 s / stride 4 s multi-frame windows through X-CLIP, stored as versioned `embeddings` rows — after the chunk is already searchable) → `build_timeline` once every chunk is terminal. Jobs carry a **priority band**: interactive uploads (chunk 0 highest) > benchmark imports > model backfills, and an optional offline budget / reserved worker keeps interactive time-to-first-searchable flat under bulk load.

**Search** — `parse` splits a query into speech / visual / on-screen sub-queries (cue heuristics, optional local-LLM decomposition); a **router** turns the configured lane weights into per-query weights — `fixed` (as configured), `heuristic` (cue multipliers), or `learned:<version>` (per-lane logistic regressions over the query embedding, trained on which lanes actually found answers in a recorded experiment). Lanes routed to 0 don't run. Candidates are fused (weighted min-max or RRF). The **dense localiser** (`search/localize.py`) then scores the query against every second of the top 10 videos (1 fps SigLIP, `dense_frames`), smooths the curve, grows a span around each peak, and returns each video's best spans, interleaved so the first page covers more videos. Videos without dense rows keep their segment hits. The cross-encoder reranker (pretrained or hard-negative-tuned) is still available (`RERANK_ENABLED=true`); with dense localisation it changed no span and cost about half of query latency, so it is off ([Phase 1 report](docs/PHASE1_REPORT.md)). The whole ranking configuration is one `SearchConfig`, which is what an experiment records.

**Benchmarks** — `scenepeek dataset import qvhighlights` registers clips + queries + ground-truth windows; `dataset fetch` enqueues `fetch_dataset_video` jobs that download each clip (yt-dlp) and push it through the same probe → extract → index pipeline as an upload, at benchmark priority. `eval run eval/experiments/qvh_val.yaml` scores it (single-video grounding or corpus-level retrieval) and writes an `experiments` row + JSON report.

More detail: [docs/architecture.md](docs/architecture.md).

## Models (all local)

| Role | Model | Notes |
|---|---|---|
| Speech-to-text | `faster-whisper` small.en (int8) | word timestamps + VAD; `mlx-whisper` backend optional |
| Vision-language (frames) | `google/siglip-base-patch16-224` | image tower in the worker, text tower in the API; keyframes for retrieval and 1 fps frames for localisation (66 s of MPS and 7.6 MB per hour of video) |
| Vision-language (temporal) | `microsoft/xclip-base-patch32` | 8-frame windows, 512-d joint space; `siglip-meanpool` is the no-new-model control; **w=0 in ranking by default** (measured, see below) |
| Text embedding | `BAAI/bge-small-en-v1.5` | 384-d, HNSW cosine in pgvector |
| OCR | RapidOCR (ONNX) | + word re-segmentation for dropped spaces |
| Keyframe captions | `Salesforce/blip-image-captioning-base` | indexed per keyframe; **off in ranking by default** (measured, see below) |
| Reranker | `BAAI/bge-reranker-base` | cross-encoder on transcript + OCR; `scripts/train_reranker.py` fine-tunes it on mined hard negatives; **off by default since Phase 1** |
| Router | per-lane logistic regression (scikit-learn) | features: bge query embedding + cue flags; labels: lane attribution from an experiment |
| Topic labels | slide headings / KeyBERT-style MMR | optional Ollama titles |

## Quick start

Requirements: Docker, ffmpeg, [uv](https://docs.astral.sh/uv/), Node 20+. On Apple Silicon the worker runs natively so it can use the GPU (MPS); everything else runs in Compose.

```sh
cp .env.example .env
make install            # backend (uv, with ML extras) + frontend (npm)
make up                 # postgres + minio + api (Docker) + web dev server
make worker             # start one worker on the host (N=3 for three)
open http://localhost:5173
```

Seed it with two synthetic narrated lectures (macOS `say` + ffmpeg, no downloads) and run the evaluation:

```sh
python scripts/make_synthetic.py                 # eval/videos/*.mp4 + eval/dataset.yaml
scripts/upload.sh eval/videos/db_lecture.mp4 "CS 4400 Lecture 7: Indexing and Latency"
scripts/upload.sh eval/videos/dist_lecture.mp4 "CS 6210 Lecture 3: Consensus and Replication"
make eval                                        # Recall@k / MRR / nDCG for the default config
```

With real videos in `eval/videos/real/` (see `eval/real/sources.yaml`): `uv run scenepeek eval real-upload` indexes them, `real-scan` + `real-auto-review` generate candidate queries, `real-label` opens the hand-labeling UI, `scenepeek dataset import scenepeek_human --dir ..` registers the set, and `make eval-suite SET=human` runs the ablations.

QVHighlights: put the `highlight_{train,val}_release.jsonl` annotation files (moment_detr release) in `data/qvhighlights/`, then

```sh
make qvh-import                      # register the dev val subset + train subset (eval/subsets/) and enqueue yt-dlp fetches
make worker N=2                      # clips are fetched, probed, extracted and indexed like uploads
cd backend && uv run scenepeek dataset status qvhighlights
uv run scenepeek eval run -c ../eval/experiments/qvh_val.yaml
```

For the fastest searches during a demo run the API on the host too (`make api-dev`) so reranking uses the GPU: ~300 ms per query across a 3 000-segment library vs ~1.2 s on CPU in Docker.

Optional dashboards: `make observability` → Grafana at http://localhost:3001.

## Evaluation

Every dataset goes through one abstraction (`scenepeek/datasets/`: videos, queries, ground-truth windows, splits) and every run is an **experiment** (`eval/experiments/*.yaml` → `scenepeek eval run`): the full `SearchConfig` (lanes, router, fusion, reranker, NMS, model versions), the code SHA and every per-query result are stored in Postgres (`experiments`, `experiment_results`) and mirrored to `eval/reports/<name>.json`. `eval compare` reports paired-bootstrap 95 % CIs and p-values on per-query deltas (10 000 resamples), Holm-corrected across every delta in the comparison, and refuses to compare runs whose dataset, index or metric version differ.

| set | videos | queries | how the queries were made | metrics | what it measures |
|---|---|---|---|---|---|
| synthetic (`eval/dataset.yaml`) | 3 generated lectures | 31 | scripted alongside the videos | overlap ±3 s → MRR / R@k | a regression harness — deliberately easy, MRR ≈ 1.0 |
| auto-generated real (`eval/real/dataset.yaml`) | 11 real videos (Blender films, MIT OCW lectures, robotics) | 119 | keyphrases / OCR strings pulled from the indexed content by `scenepeek eval real-scan` + heuristic review | overlap | near-verbatim recall; **circular** by construction and 89 % speech-derived |
| **hand-written** (`eval/real/human.yaml`) | 9 of those videos | **41** (18 visual, 10 speech, 6 OCR, 7 multi) | a person watched the videos and typed what they would search for (`scenepeek eval real-label`) | overlap | real intent, paraphrase, silent scenes, **OCR and speech** — content the public benchmarks don't have |
| **QVHighlights** (Lei et al., 2021) | 150 s YouTube clips: a 150-clip dev subset of val and a sealed 150-clip held-out subset | ≈ 1 query / clip, 2 s-granular moment windows | the published benchmark, fetched with yt-dlp and indexed through the real pipeline | **R1@0.5, R1@0.7, mAP** (the literature's) + MRR | large-scale, third-party ground truth; single-video grounding (`scope: video`, comparable to published numbers) and corpus-level retrieval (`scope: dataset`) |

Rules (dev vs sealed held-out partitions, metric definitions, comparability guard, statistics): [`eval/PROTOCOL.md`](eval/PROTOCOL.md). `make bench SET=qvh_val|human` reproduces the tables below at one clean commit into `eval/results/<sha>/`. Both sets are **dev** sets: every default was chosen on them.

### Held-out results (pre-registered, run once)

QVHighlights val held-out subset: 130 of 150 clips are online, 134 queries. The comparison, metrics and success criterion were committed before each run ([`eval/PROTOCOL.md`](eval/PROTOCOL.md)).

| | Phase 0 | Phase 1 (default) | Δ [95 % CI] |
|---|---|---|---|
| **within one video**: mAP | 0.047 | **0.288** | +0.241 [+0.187, +0.295] |
| R1@0.5 / R1@0.7 | 0.187 / 0.045 | **0.507 / 0.328** | +0.321 / +0.284 |
| **479-video library, end to end**: R1@0.5 | 0.067 | **0.284** | +0.216 [+0.142, +0.291] |
| mAP | 0.021 | **0.172** | +0.151 [+0.107, +0.199] |
| MRR | 0.514 | 0.556 | +0.042 [−0.005, +0.088] (n.s.) |
| latency p50 / p95 | 380 / 762 ms | **194 / 302 ms** | |

Everything is Holm-significant (p < 1e-4) except MRR. The best possible ordering of Phase 0's own segments scores mAP 0.089 on the same clips. Phase 1 is zero-shot: same models, nothing trained.

The dev tables below are the **Phase 0 baseline** (commit `491b5aa`), kept for reference. Phase 1's dev, train and corpus-scope tables are in [`docs/PHASE1_REPORT.md`](docs/PHASE1_REPORT.md).

<!-- eval-tables:begin -->
**QVHighlights val, dev subset** (130 of 150 clips still online, 132 queries, single-video grounding; commit `491b5aa`; official metric code)

| system / baseline | R1@0.5 | R1@0.7 | mAP | MRR (±3 s overlap) |
|---|---|---|---|---|
| ScenePeek default (fusion + rerank) | 0.189 | 0.068 | 0.054 | 0.842 |
| SigLIP frames only | 0.159 | 0.053 | 0.045 | 0.887 |
| dense text only | 0.083 | 0.023 | 0.027 | 0.667 |
| *random segment ranking* | 0.037 | 0.011 | 0.023 | 0.580 |
| *BM25 (transcript + OCR)* | 0.053 | 0.008 | 0.022 | 0.551 |
| *whole clip* | 0.083 | 0.076 | 0.067 | 1.000 |
| *oracle ranking of the indexed segments* (ceiling) | 0.462 | 0.144 | 0.113 | 1.000 |

Beats random, BM25 and text-only significantly (paired bootstrap, Holm-corrected); **does not beat predicting the whole clip on mAP or R1@0.7**, and sits far below what its own segmentation allows. Overlap-MRR is near-saturated in this setting (random: 0.58, whole clip: 1.0) and should not be read as quality. Different regime from published numbers (subset, zero-shot, segment index): not comparable.

**Hand-written queries** (41 over 9 videos, corpus-level retrieval)

| system / baseline | MRR | hit@1 | hit@10 |
|---|---|---|---|
| ScenePeek default | 0.506 | 0.415 | 0.658 |
| no rerank | 0.492 | 0.390 | 0.658 |
| SigLIP frames only | 0.429 | 0.366 | 0.561 |
| without the visual lane | 0.323 | 0.268 | 0.390 |
| dense text only | 0.305 | 0.268 | 0.342 |
| *BM25* | 0.369 | 0.342 | 0.463 |
| *random* | 0.006 | 0.002 | 0.022 |

Removing the visual lane (−0.18) or using dense text alone (−0.20) is significantly worse; the lead over BM25 (+0.14) is **not** significant after Holm correction at n = 41.

Full tables, per-modality breakdowns and CIs: `eval/results/491b5aa/*/compare.md`. Reports before 2026-12 are archived in `eval/results/historical/` and are not comparable with these (no provenance, pre-fix index).
<!-- eval-tables:end -->

### What the numbers say

*Findings from the 2026-09 ablations on the dev sets (pre-v2 protocol, uncorrected for multiple comparisons): hypotheses to re-test, not established results.*

- **Hand-written queries are much harder than generated ones** (MRR 0.51 vs 0.63). The gap is the cost of circular evaluation — a dataset generated from the index flatters the index.
- **Fusion earns its keep on real queries.** Dense text alone scores MRR 0.31 on hand-written queries (−0.20, significant). On the generated set the cross-encoder (−0.21) and the keyword lane (−0.11) are the two largest contributors.
- **The visual lane is essential *and* harmful, depending on the query.** Removing SigLIP takes hand-written visual queries from MRR 0.33 to **0.00** — and it was the *only* lane to find 14 of the 41 answers — yet removing it *improves* the speech-heavy generated set by +0.10 (significant) and speech-only queries in both sets. The lanes aren't the problem; per-query routing is. The planner still runs every lane on every query with cue-nudged weights; a query-type classifier is the next step.
- **Weighted min-max fusion replaced RRF.** RRF gives a lane's rank-1 candidate nearly full credit even when that lane has nothing relevant. With the caption lane still in ranking the switch was worth +0.05 MRR overall and +0.09 on visual queries (both significant); with captions out the two methods are within noise (weighted 0.506 vs RRF 0.485), so weighted stays as the default that never lost.
- **Captions were built, measured, and turned off.** BLIP-base captions (`"a lion and the girl"` for a dog, `"a panda bear"` for the rabbit, `"a robot sitting in a room"` ×4 across four different actions) never helped: −0.03 MRR on hand-written queries at the default weight, and no better at lower weight, out of the rerank passage, or with either fusion method. The lane, migration and backfill (`scenepeek reindex-captions`) stay in place for a stronger, action-aware captioner; the negative result is kept here on purpose.
- **Lane attribution shows the headroom.** Some lane has the right answer in its own top-10 for 80 % of hand-written queries (94 % of generated ones); the fused system surfaces it for 66 % (76 %). That gap is what better routing and fusion can still recover.
- **Temporal (X-CLIP) embeddings don't help on lectures and films — yet.** On the hand-written set the multi-frame lane finds the answer alone for 27 % of queries vs 66 % for SigLIP frames; adding it is −0.02 MRR (CI includes 0), replacing frames with it −0.04. These queries describe static scenes ("River", "the slide about…"), not actions. The lane stays indexed for every chunk at weight 0, so the QVHighlights action queries can settle it.
- **A learned router beats the hand-written heuristics by +0.008 MRR** on the hand-written set when trained on only 96 auto-generated queries (holdout AUC: visual 0.85, OCR 0.81, keyword 0.77, speech 0.69). Within noise at this size; the training signal is real, the training set is not big enough. QVHighlights train (7 k queries) is the intended one.

## Measured on an M3 Pro (18 GB)

**Per-stage model cost** on one 60 s lecture chunk (`scripts/bench_models.py`, [`docs/benchmarks/models_m3pro.json`](docs/benchmarks/models_m3pro.json)):

| stage | model | device | cost |
|---|---|---|---|
| ASR | faster-whisper small.en int8 | CPU (CTranslate2 has no MPS) | 6.8 s per 60 s → **8.8× realtime** |
| visual embedding | SigLIP base | MPS | 19 ms / keyframe |
| OCR | RapidOCR | CPU | 128 ms / keyframe |
| captions | BLIP base | MPS | 334 ms / keyframe — the most expensive per-image stage |
| text embedding | bge-small | MPS | 0.7 ms / segment |
| rerank | bge-reranker-base, top 30 | MPS | 39 ms / query |

Run the same script on a free Kaggle/Colab T4 to fill in the GPU column; `WHISPER_DEVICE=auto` picks CUDA when it exists.

**Workers on one machine** ([`docs/benchmarks/workers_m3pro.json`](docs/benchmarks/workers_m3pro.json)) — seven hour-long lectures indexing concurrently:

| workers | chunks / min | 1-min load avg (11 cores) |
|---|---|---|
| 3 | 6.05 | 26 and climbing |
| 2 | **7.6** | 15, flat |

Two workers out-index three: CTranslate2 already multithreads inside each process, so a third worker only adds contention. Horizontal scaling is for more machines (or GPU workers via `--queues ml`), not for oversubscribing one CPU.

**Workload isolation** ([`docs/benchmarks/isolation_m3pro.json`](docs/benchmarks/isolation_m3pro.json), `scripts/bench_isolation.sh`) — a 2-minute upload arrives while ~1 400 offline backfill jobs (temporal re-encoding of the whole library, priority −200) are queued, 2 workers:

| layout | time to first searchable | time to ready |
|---|---|---|
| 2 shared workers, priority order only | 24.5 s | 24.6 s |
| 2 shared workers + `OFFLINE_MAX_RUNNING=1` | 30.1 s | 30.3 s |
| 1 shared + 1 reserved (`--min-priority 0`) | 25.2 s | 26.7 s |

With ~1 s offline jobs, strict priority ordering alone already keeps the interactive upload at the unloaded ~20–25 s; the budget and reserved-worker knobs are for offline jobs that hold a worker for minutes (benchmark ASR of a 150 s clip), which is what the QVHighlights import is — the table gets re-measured under that load.

| metric | value |
|---|---|
| Time to first searchable segment | ~20 s after upload for short clips (2026-09); not measured for long videos |
| Search latency (host, MPS) | Phase 1 default: p50 194 ms / p95 302 ms across 479 videos (27 h, 96.6k dense seconds); candidate lanes 118 ms, localisation 20 ms. Phase 0 with rerank: p50 380 ms |
| Dense-frame scan | exact top-600 over all 96.6k seconds: 17.5 ms p50, no index; an HNSW index takes 7 ms at recall 0.90 and doubles storage (`scripts/phase1_dense_ann.py`) |
| Search latency (Docker, CPU) | ≈ 1.2 s with rerank (top-15), ≈ 110 ms without |
| Crash recovery | worker dies mid-chunk → reaper requeues after lease expiry → retry reuses the checkpointed transcript, no duplicate rows (`tests/test_recovery.py`) |

## Limitations and known failure modes

- **Visual retrieval is the weak modality.** Zero-shot SigLIP on homogeneous footage (an animated film, a lecture hall) collapses onto a few "hub" frames — three different Big Buck Bunny queries all returned the end-credits card. Hand-written visual queries score MRR ≈ 0.3. Action queries ("robot unscrews", "dog fetches a branch") are essentially unanswerable with per-frame models.
- **Routing is the largest measured loss, and the learned router is only as good as its training set.** With 96 training queries it is a wash; the infrastructure to train it on thousands (QVHighlights train + recorded lane attribution) is in place, the number is not yet.
- **Finding the right video is half the remaining loss.** On held-out data the right video ranks first for 52 % of queries (479 videos), and given that, the top span is correct at IoU ≥ 0.5 for 55 %. Both rest on zero-shot similarity plus heuristics.
- **Localisation is visual-only.** On hand-written speech and OCR queries the dense localiser moves spans off the moment where the words are said or shown (exploratory: speech MRR 0.50 → 0.30, n = 10). Every fixed mix of transcript and frame evidence lost on QVHighlights train ([Phase 1 report §5](docs/PHASE1_REPORT.md)).
- **OCR is only as good as the slide.** Corrupted OCR ("A marti zed Analysis") defeats both lexical and semantic matching; the OCR lane helps OCR-style queries and is neutral elsewhere.
- **Chunk boundaries.** Segment context never crosses the 60 s chunk edge, and a word straddling the edge can be dropped.
- **Single-tenant demo.** No auth, no pagination, no rate limiting; the API returns the whole library.
- **n = 41.** The human set is large enough to reverse two conclusions from the generated set, not large enough to tune weights on without overfitting. That is why the public benchmark exists in this repo.

## Design decisions

- **Postgres for everything** (pgvector + FTS + the job queue) — one transactional store, no vector-store/DB sync problem, metadata filters are plain `WHERE`.
- **Hybrid runtime** — infra in Compose, the ML worker native on the host so it can use the Apple GPU; the same package has a CPU/CUDA worker image.
- **The API loads only text-side encoders**; all audio/image inference lives in workers.
- **Chunks are the unit of work** — idempotent, retryable, small; the expensive stage (ASR) is checkpointed so a retry after an embedding/OCR failure doesn't redo it.
- **Measure before tuning** — every ranking default that changed in this repo (fusion method, caption weight, temporal weight) changed because a paired-bootstrap comparison said so; every experiment is reproducible from its stored config.
- **Versions coexist, nothing is overwritten** — a new encoder is backfilled at the lowest priority into `embeddings` under its own `model_key` with its own partial HNSW index, compared in an experiment, and only then does the old version get retired.
- **Benchmarks use the real pipeline** — QVHighlights clips are downloaded and indexed like uploads (ASR, frames, OCR, temporal), never imported as precomputed features, so the benchmark exercises the same code path a user hits.
- **Isolation by priority, not by infrastructure** — one queue table, priority bands, an offline concurrency budget and `--min-priority` reserved workers instead of a second queue system.

More: [docs/architecture.md](docs/architecture.md).

## Repo layout

```
backend/scenepeek/
  api/        FastAPI routers (videos, search, jobs, metrics)
  jobs/       Postgres queue (lease / heartbeat / retry / reap) + worker loop
  pipeline/   probe → extract → index → timeline stages, chunking, segmentation, keyframes
  ml/         lazy model singletons: whisper, siglip, video (X-CLIP / mean-pool), text_embed, ocr, reranker, versions
  search/     config (SearchConfig), planner (parse), routing (fixed / heuristic / learned), candidate lanes, fusion, service
  datasets/   benchmark adapters (QVHighlights, local YAML sets), importer, fetch jobs
  eval/       metrics (overlap + IoU/mAP + lane attribution), experiment runner, report (bootstrap CIs), negatives (mining), labeling UIs
frontend/     Vite + React + TS + Tailwind: Library, Search, Video detail, System
eval/         dataset.yaml, experiments/, reports/, videos/
scripts/      make_synthetic.py, upload.sh, bench_workers.sh, bench_isolation.sh, bench_models.py, train_reranker.py, eval_tables.py
docs/         architecture.md, benchmarks/, observability/ (Prometheus + Grafana provisioning)
.github/      CI: ruff + pytest (Postgres service) + vitest + build
```

## Development

```sh
make test        # pytest — queue, recovery, search, eval, LLM fallbacks (throwaway DB on the compose Postgres)
make lint        # ruff
make eval-suite SET=human   # ablations + paired-bootstrap comparison (SET=auto | qvh_val)
scenepeek eval list          # recorded experiments; router train <experiment>; mine-negatives <experiment>
scenepeek backfill temporal --model <encoder>; scenepeek versions   # add / list / retire model versions
cd frontend && npm test   # vitest
make api-dev     # API on the host with auto-reload (uses MPS for encoders)
make web-dev     # Vite dev server on the host
docker compose --profile docker-worker up worker   # CPU worker in a container (Linux/GPU hosts)
```
