# ScenePeek: Flagship Technical Audit and Strategy

*Audit date: 2026-12-07 · Repository HEAD `10eef69` · Auditor role: principal engineer / retrieval reviewer*

This document is an evidence-based review. Every finding is tagged:

- **[F]** Fact, verified in code, artifacts or command output.
- **[O]** Observation, a judgment drawn from the facts.
- **[H]** Hypothesis, plausible but not yet measured. It needs the check named next to it.
- **[R]** Recommendation.

Backend references use `path:line` relative to `backend/scenepeek/` unless they start with `backend/`, `frontend/`, `eval/`, `docs/` or similar. Line numbers refer to HEAD `10eef69`.

---

## 0. What was executed during this audit

| Command | Purpose | Result |
|---|---|---|
| `git log`, `git ls-files`, `wc -l`, `cat`/`sed`/`grep` over the tree | read the code | ~12.9 k lines across backend, frontend and scripts |
| `uv run --no-sync pytest -q` on the 9 DB-independent test files | existing tests | **44 passed** |
| DB-backed tests (`test_queue`, `test_recovery`, `test_datasets`, `test_experiment`, `test_negatives`, `test_temporal`) | — | **Not run.** The Docker daemon was down, and starting it was out of scope. Their status is unverified locally. |
| `npx --no-install vitest run` (frontend) | existing tests | **Failed at startup.** `node_modules` holds only `@rolldown/binding-linux-arm64-*`. See §4, bug B13. |
| Python one-liners over `eval/reports/*.json` | audit recorded results | summarized in §9 |
| A scratch script over `data/qvhighlights/highlight_val_release.jsonl` ∩ `eval/subsets/qvh_val_150.txt` | **new trivial baselines** (pure arithmetic over local annotations, no models) | §9.3 |
| `grep` over the installed `transformers/models/x_clip/modeling_x_clip.py` | verify X-CLIP scoring path | §5.4 |
| 3 web searches (pgvector ef_search, Moment-DETR numbers, X-CLIP) | prior-art and facts | cited inline |

Nothing was installed, downloaded, trained or modified, apart from this file and a throwaway script in the session scratchpad.

---

## 1. Executive summary

**What ScenePeek is today [F]:** a single-tenant, local-first video moment search system. Uploaded videos go through a Postgres-backed job queue. A worker probes the video, cuts it into 60 s chunks, extracts keyframes at 1 fps with phash scene changes, and runs Whisper ASR. It segments the transcript into ~10 s units and indexes six "lanes" into pgvector, Postgres FTS and pg_trgm: bge text, FTS, SigLIP frames, OCR, BLIP captions and X-CLIP windows. Search parses the query with regex cues and routes lane weights. It then fuses the lanes with min-max or RRF, reranks the top 30 with bge-reranker-base, and applies temporal NMS. A React UI plays results, explains them, and shows indexing progress and a topic timeline. A recorded-experiment harness stores the SearchConfig, the per-query rows and the bootstrap CIs.

**Verdict [O]:** The engineering hygiene is already above typical undergraduate level. Queue semantics, checkpointed retries, versioned embeddings, experiment provenance and honest negative results all stand out. But the project's central claim, *"intelligent multimodal moment retrieval"*, is **not yet supported by evidence that would survive a strong interviewer**:

1. **The QVHighlights numbers exist but would embarrass the project if published without context, and they aren't in the README.** `eval/reports/qvh_val.json` (n=132, HEAD) gives MRR 0.835, R1@0.5 0.197, R1@0.7 0.068 and mAP 0.057. A *uniformly random ranking* of 10 s segments already scores **MRR ≈ 0.58** under the same ±3 s overlap metric. The **oracle** best 10 s segment caps R1@0.5 at **0.46** and R1@0.7 at **0.15** (§9.3). For reference, Moment-DETR reports val R1@0.5 53.9 / R1@0.7 34.8 / mAP 32.2 ([NeurIPS'21 supplement](https://papers.neurips.cc/paper_files/paper/2021/file/62e0973455fd26eb03e91d5741a4a3bb-Supplemental.pdf)). The retrieval unit, not the ranking, is the binding constraint on temporal precision.
2. **The vector lanes probably return far fewer candidates than configured.** `search_candidates=200`, but pgvector HNSW returns at most `hnsw.ef_search` rows, 40 by default ([pgvector 0.8.0 notes](https://www.postgresql.org/about/news/pgvector-0.8.0-released-2952/)). `ef_search` and iterative scans are never set anywhere in the repo. With `video_id = ANY(:vids)` filters, which every experiment uses, post-filtering can shrink the list further [H, verify with `EXPLAIN ANALYZE`]. Every ablation in the README was measured on top of this.
3. **The evaluation is tuned on its own test set.** Every ranking default that "changed because a paired-bootstrap comparison said so" was chosen on the 41-query human set, the same set that is reported as the headline. There is no dev/test split and no multiple-comparison control. The README ablation table also mixes runs from three commits (`4f16c7a`, `c5d5593`, `f78b680`).

**Biggest strengths [F]:** a correct `SKIP LOCKED` queue with heartbeats, a reaper and DB-clock scheduling; ASR checkpointing so retries skip Whisper; priority bands with offline budgets and a measured isolation benchmark; versioned embeddings with partial HNSW indexes; full-config experiment provenance with paired bootstrap; lane-attribution analysis ("ceiling 0.80 vs fused 0.66"); and a candid limitations section.

**Recommended identity [R]:** *"An evidence-grounded, compute-aware video moment search engine."* Retrieval runs over a cheap coarse index. Temporal boundaries are then refined on the candidates only, and each answer comes with checkable multimodal evidence. Every stage is justified on a held-out public benchmark against strong baselines. The single central technical contribution should be **coarse-to-fine temporal localization with query-adaptive compute**: retrieve segments cheaply, then spend dense frame and word-level compute only on the top-k to produce tight spans. It attacks the measured bottleneck (IoU capped by segmentation), it is measurable with standard metrics, and it is achievable on a laptop GPU.

**Immediate next task [R]:** fix the retrieval-correctness foundations (P0-1 to P0-4: `ef_search` / iterative scans, the blocking event loop, LLM nondeterminism, priority band overlap). Then re-establish baselines with a clean dev/test protocol (P1-1) **before** building anything new.

---

## 2. Current architecture and end-to-end flow (reconstructed from code)

```
Browser (Vite/React) ──REST──> FastAPI (async; text-side encoders + reranker in-process)
   │  presigned PUT/GET                    │
   └──────────────> MinIO <────────────────┤
                                           v
                    Postgres 16 + pgvector + pg_trgm
                    (videos, video_chunks, segments, frames, utterances, embeddings,
                     topics, jobs, datasets, experiments, training_examples, metric_samples)
                                           ^
Worker ×N (sync SQLAlchemy, one job at a time; heartbeat thread; reaper every 30 s)
   ffmpeg · faster-whisper · SigLIP · RapidOCR · BLIP · bge · X-CLIP
```

### 2.1 Upload → index lifecycle [F]

1. `POST /api/videos` (`api/routers/videos.py:72`) creates a `Video` (status `uploading`, band `INTERACTIVE=100`) and returns a presigned PUT URL. The browser uploads directly to MinIO.
2. `POST /{id}/complete` (`videos.py:96`) HEADs the object and enqueues `probe_video` (idempotency key `probe:{id}`, priority 110).
3. **`probe_video`** (`pipeline/probe.py:19`) downloads the *entire* original into the per-host cache (`media.cached`, `pipeline/media.py:231`) and runs ffprobe. It then remuxes or transcodes the whole file to h264/720p `web.mp4`, extracts the full 16 kHz mono WAV, and writes a poster. It plans fixed 60 s chunks (`pipeline/chunking.py:13`, tail <15 s merged) and enqueues `extract_chunk` per chunk at `chunk_priority(band, idx) = band + bonus − idx` (`jobs/priority.py:13`).
4. **`extract_chunk`** (`pipeline/extract.py:22`, cpu queue) samples at 1 fps with ffmpeg and keeps a frame when its phash Hamming distance is ≥8 or 8 s have passed (`pipeline/frames.py:32`). It uploads keyframes plus a JSON manifest, then enqueues `index_chunk`.
5. **`index_chunk`** (`pipeline/index.py:34`, ml queue) runs in order:
   - ASR on a ±1 s padded slice. Words are clipped to the chunk and the transcript is checkpointed to S3 with the model name (`index.py:66-109`).
   - `plan_segments` (`pipeline/segment.py:26`): 6–15 s windows snapped to utterance ends, never crossing the chunk, with ±15-word context.
   - Up to 3 phash-distinct keyframes per segment (`frames.py:49`).
   - Batched bge passage embeddings of `context_text`, SigLIP image embeddings, optional BLIP captions deduplicated by phash, and RapidOCR deduplicated by phash.
   - **One transaction** (`index.py:195-269`): delete and reinsert the chunk's segments and utterances, insert frames, mark the chunk `done`, set `first_searchable_at`, call `finalize_if_complete`, and enqueue `encode_temporal`.
6. **`encode_temporal`** (`pipeline/temporal.py:29`, vision queue, priority −10) re-decodes the chunk at 1 fps and embeds 8 s/4 s-stride windows with X-CLIP into `embeddings` (dimensionless vector). On first use it builds a partial expression HNSW per `(kind, model_key)` (`temporal.py:118`).
7. **`build_timeline`** (`pipeline/timeline.py:121`) runs once every chunk is terminal: embedding-drift and slide-heading topic segmentation, with labels from KeyBERT-style MMR or optional Ollama.

### 2.2 Query lifecycle [F]

`POST /api/search` (`api/routers/search.py:12`) → `search()` (`search/service.py:101`):

1. **`plan()`** (`search/planner.py:180`), *synchronous in the event loop*: regex `parse()` splits the query into speech, visual and OCR sub-queries and detects cues. If Ollama is reachable, `llm.decompose()` makes a **blocking `httpx.post` with an 8 s timeout** (`ml/llm.py:51`). The router (`search/routing.py`) then scales the base lane weights. The options are `fixed`, `heuristic` (default; multiplicative cue nudges) or `learned:<v>` (per-lane logistic regression on bge plus cue features, `search/learned_router.py:65`).
2. **Encode** the lanes with weight > 0 in `asyncio.to_thread`: bge query, SigLIP text, X-CLIP text.
3. **Candidates** (`search/candidates.py`): parallel `asyncio.gather`, one session per lane:
   - text: HNSW on `segments.text_embedding`
   - visual: HNSW on frames, `LIMIT 3k`, max-pooled to segment
   - lexical: `websearch_to_tsquery('english')` with `ts_rank_cd`
   - OCR: `simple` FTS **OR** `word_similarity() > 0.45`
   - caption: HNSW
   - temporal: HNSW on `embedding::vector(dim)`, max-pooled, best window kept
4. **Fuse** (`search/fusion.py:27`): per-lane min-max normalization × weight, summed. RRF is the alternative.
5. **Hydrate** the top `max(30, 4·limit)` segments and **rerank** the top 30 with bge-reranker-base on `transcript + "[on screen]" + OCR`, using the *speech* sub-query (`service.py:219-269`). This also runs **synchronously in the event loop**. The final score is `0.5·sigmoid(rerank) + 0.3·fused/max + 0.2·w_vis·visual_minmax`.
6. **Temporal NMS** (`search/dedup.py:16`): a 12 s window, at most 3 hits per video.
7. The response carries presigned keyframe, poster and playback URLs, an escaped snippet with `<mark>`, per-lane signals and stage timings.

### 2.3 Display [F]

`frontend/src/pages/Search.tsx` renders example chips, ranking sliders persisted in the URL, the query-plan badges, and result cards with keyframe thumbnails, timestamps, a "why?" panel and signal chips. Clicking opens a sticky player that seeks to `start_s` (`frontend/src/components/VideoPlayer.tsx:23`). `VideoDetail` adds the topic timeline, the transcript and in-video search markers.

### 2.4 Failure, retry, recovery [F]

- Handler exceptions trigger `q.fail`: exponential backoff (5 s·2ⁿ, cap 300 s, jitter) until `max_attempts=3`, then `dead` (`jobs/queue.py:196`). `NonRetryableError` goes straight to dead (ffprobe failures, missing rows).
- A chunk records its error and goes back to `pending`, or to `failed` on the final attempt (`index.py:341`). `finalize_if_complete` flips the video to `ready` or `failed`.
- A worker crash stops the heartbeat (10 s). Any worker's reaper (every 30 s) requeues jobs silent for 90 s, or marks them dead and fails the chunk (`jobs/worker.py:80`, `index.py:358`).
- A retry after ASR reuses the S3 transcript checkpoint (`index.py:71`).
- Manual `POST /{id}/retry` resets dead jobs and failed chunks (`videos.py:185`).

---

## 3. Component implementation and verification status

| Component | Status | Evidence |
|---|---|---|
| Postgres job queue (lease/heartbeat/backoff/reap) | **Implemented and verified (CI)**; not re-run locally | `jobs/queue.py`; 9 tests in `backend/tests/test_queue.py` (DB) |
| Crash recovery + transcript checkpoint | **Implemented and verified** (checkpoint test passed locally; recovery test is DB-backed) | `backend/tests/test_recovery.py`, `backend/tests/test_index_checkpoint.py` |
| Probe/extract/index pipeline | **Implemented, verified by use** (real videos indexed; reports exist) | `eval/reports/*.json` reference indexed segments |
| Incremental searchability | **Implemented**; the "~20 s for long videos" claim is **unverified for long or non-h264 videos** (B9) | `probe.py:40-63` processes the whole file before chunk 0 |
| Segmentation (speech-snapped) | **Implemented and unit-tested** | `backend/tests/test_segmentation.py` |
| bge text, FTS, SigLIP and OCR lanes | **Implemented and measured** (human/auto/QVH) | reports |
| BLIP caption lane | **Experimental, measured negative, off in ranking** (still computed at index time, B11) | `core/config.py:59,81` |
| X-CLIP temporal lane | **Experimental, measured null, w=0, but always indexed.** The scoring path is likely mis-specified (§5.4). | `pipeline/temporal.py`, `ml/video.py` |
| Versioned embeddings + partial HNSW | **Implemented**; index use by the planner **unverified** (H2) | `models/embedding.py:48`, `candidates.py:136` |
| Heuristic router | **Implemented, measured** (≈ fixed: −0.003 MRR) | `routing.py:27` |
| Learned router | **Implemented, weakly measured** (96 train / 23 holdout; +0.008 MRR, CI spans 0) | `models/router/v1.json` |
| Hard-negative mining | **Implemented; mined only from the human *test* set** (`data/negatives/human_temporal.jsonl`) | `eval/negatives.py` |
| Reranker fine-tuning | **Stub-level / never run**: `models/reranker/` is empty; `qvh_val_rerank_hn.yaml` points to a missing checkpoint | `scripts/train_reranker.py` |
| QVHighlights adapter + fetch | **Implemented and exercised** (132 val queries scored) | `datasets/qvhighlights.py`, `eval/reports/qvh_val*.json` |
| QVH results in README | **Documented as "tooling but no numbers"; the numbers actually exist** | README §Evaluation vs `eval/reports/qvh_val.json` |
| `make eval-suite SET=qvh_val` | **Broken**: the default VARIANTS (`no_ocr`, `no_lexical`, `with_caption`, `ocr_damped`, `visual_damped`) have no `qvh_val_*.yaml` | `Makefile`, `eval/experiments/` |
| Experiment provenance | **Implemented**; it misses the effective LLM state and runtime settings (B3) | `eval/experiment.py:235` |
| Topic timeline | **Implemented, unit-tested (3 tests), unevaluated** for quality | `pipeline/timeline.py` |
| Prometheus/Grafana, System page | **Implemented, unverified** in this audit | `core/metrics.py`, `docs/observability/` |
| Alembic migrations | **Implemented but non-deterministic** (B12); never exercised by tests | `backend/alembic/versions/20260913_initial_schema.py:25` |
| Frontend | **Implemented**; local tests and build **broken on host** (B13) | §0 |
| Auth, multi-tenant, pagination, rate limiting | **Not implemented** (README admits it) | — |
| Quick start (`cp .env.example .env`) | **Broken on a fresh clone**: `.env.example` is in `.gitignore` and untracked | `.gitignore` last line; `git ls-files` |

---

## 4. Critical bugs and unfinished functionality

Severity reflects impact on correctness or credibility, not effort.

| # | Severity | Finding | Evidence | Fix sketch |
|---|---|---|---|---|
| **B1** | Critical (retrieval) | **The HNSW candidate cap.** `search_candidates=200` and the visual subquery's `LIMIT 600` cannot be satisfied: pgvector HNSW returns ≤ `hnsw.ef_search` (default 40) rows per index scan. `ef_search` and `iterative_scan` are never set. Filtered scans (`video_id = ANY`) post-filter those ≤40 rows, which can starve a lane when the planner picks the HNSW path [H: confirm with `EXPLAIN ANALYZE` on the QVH and human scopes]. | `grep -r ef_search` → no hits; `candidates.py:28-74,136-160`; pgvector docs ([source](https://www.postgresql.org/about/news/pgvector-0.8.0-released-2952/), [Neon guide](https://neon.com/docs/ai/ai-vector-search-optimization.md)) | `SET LOCAL hnsw.ef_search = max(k, 100)`; `SET LOCAL hnsw.iterative_scan = relaxed_order` (pgvector ≥0.8, which the floating `pg16` tag most likely is); for small filtered sets use exact scan; pin the image tag. Add a test that asserts `len(lane) == min(k, N)`. |
| **B2** | High (latency / availability) | **The event loop is blocked.** `plan()` (regex plus an optional sync Ollama call with 8 s timeout and a 1 s availability ping) and `_final_scores()` → `rerank_scores` (≈39 ms MPS, ~1 s CPU per README) run on the asyncio loop. While one request reranks, every other request stalls, including `/health` and the library polling. | `service.py:108,168`; `planner.py:169`; `llm.py:28,54` | Move `plan` and rerank into `asyncio.to_thread` or a dedicated inference executor; a bounded semaphore gives backpressure. |
| **B3** | High (reproducibility) | **Silent LLM nondeterminism.** `ollama_auto=True` by default: if an Ollama server happens to be running, every query, *including evaluation runs*, is rewritten by qwen2.5:3b. The experiment row records `spec.settings` overrides but not the effective `llm.enabled()` state or the plan `source`. Availability is cached per process forever. | `core/config.py:66`; `llm.py:21-43`; `eval/experiment.py:163-176` (no `plan.source` stored) | Default `ollama_auto=False`; record `plan.source` per query and the effective settings in `Experiment.config`; fail the eval if the state differs from the spec. |
| **B4** | High (scheduling logic) | **Priority bands overlap.** `chunk_priority = band + bonus − idx`. An interactive video longer than ~100 chunks (100 min) gets **negative** priorities, so its tail chunks are (a) counted as *offline* by the budget (`priority < 0`), (b) refused by reserved `--min-priority 0` workers, and (c) out-prioritized by benchmark chunk 0 (−100) once idx > 200. `encode_temporal` subtracts another 10. | `jobs/priority.py:13-17`; `jobs/queue.py:46-49` | Encode the band as a separate column (`band`, `seq`) and `ORDER BY band DESC, seq`; or clamp `idx` within band width. Add a property test. |
| **B5** | High (data integrity) | **No fencing on job completion.** `_COMPLETE_SQL`, `_RETRY_SQL` and `_DEAD_SQL` don't check `locked_by = :worker` or `status='running'`. A worker that stalls past the 90 s lease (laptop sleep, network partition, a starved heartbeat) is reaped. Another worker re-runs the job, and both then write. `index_chunk`'s delete+insert is not serialized, so two concurrent transactions can each delete nothing and insert, leaving **duplicate segments**. There is no unique constraint on `segments(chunk_id, index)`. A late `complete()` can also flip a `dead` job back to `succeeded`. | `jobs/queue.py:61-76`; `index.py:196-234`; `models/segment.py` (no unique) | Pass `locked_by` and `attempts` as a fencing token in every terminal UPDATE (`WHERE id=:id AND locked_by=:w AND status='running'`); add `UNIQUE(chunk_id, index)` on segments; take `SELECT … FOR UPDATE` on the chunk row inside the write transaction. |
| **B6** | Medium | **Delete races with in-flight jobs.** `DELETE /videos/{id}` cascades away job rows while workers are running them. Workers then crash on `s.get(...)` returning None, and their uploads re-create S3 objects after `delete_prefix`, leaving orphans. Host media caches (original, web.mp4, WAV, sampled frames) are never cleaned for uploads. | `videos.py:219-226`; `temporal.py:114` (cache drop only for non-uploads) | Soft-delete (`status='deleting'`), have handlers check it, then GC. |
| **B7** | Medium | **`complete_upload` is not idempotent with respect to status.** Calling it on a `ready` video sets the status back to `uploaded`, and the probe enqueue is a no-op because the key exists, so the video is stuck as `uploaded`. | `videos.py:104-115` | Guard on current status. |
| **B8** | Medium (perf) | **Keyframes are re-downloaded on the same host.** `extract` writes `work/chunk_i/frames/f_00001.jpg`, while `index._frame_path` looks for `work/chunk_i/keyframes/{t_ms}.jpg`, which never exists. Every keyframe is therefore fetched from MinIO even on the same host, contrary to the comment. | `extract.py:39`, `index.py:273-278` | Write keyframes to the path index reads. |
| **B9** | Medium (claim) | **"Long videos searchable in ~20 s" is unverified.** Probe downloads the full original, transcodes the **whole** file, and extracts full audio *before* chunk 0 is planned. A 2 h non-h264 upload will take minutes. The 24.5 s isolation number was for a 2-min clip. | `probe.py:35-63`; README line 27 | Plan and enqueue chunk jobs right after ffprobe; extract per-chunk audio and frames directly from the original via range seeks; transcode the web rendition in parallel at lower priority. |
| **B10** | Medium | **The OCR lane does an O(N) scan.** `word_similarity(:raw, ocr_text) > :trgm` as a function call cannot use the GIN trigram index; only the `<%` operator with `pg_trgm.word_similarity_threshold` can. Every OCR-lane query scans every segment with non-empty OCR [H: `EXPLAIN`]. | `candidates.py:112-121` | Use `:raw <% ocr_text` with `SET LOCAL pg_trgm.word_similarity_threshold`. |
| **B11** | Low–Med (cost) | **Disabled lanes still pay full indexing cost.** BLIP captions (334 ms/keyframe, the most expensive per-image stage) and X-CLIP windows (a second full 1 fps decode) are computed for every chunk although both are weight 0. | `core/config.py:59,83`; `docs/benchmarks/models_m3pro.json` | Default both off; compute them on demand via backfill when an experiment needs them. |
| **B12** | Medium (ops) | **Migrations are generated from live models.** `0001` runs `Base.metadata.create_all(...)` from *current* models, and later migrations add columns only when they are missing. A fresh DB and an upgraded DB therefore converge only by accident, and a downgrade is meaningless. Tests use `create_all` and never run Alembic. | `backend/alembic/versions/20260913_initial_schema.py:25`; `backend/tests/conftest.py:24` | Freeze explicit DDL per revision; add a CI step `alembic upgrade head && alembic check`. |
| **B13** | Medium (DX) | **Host frontend tests and build are broken.** The compose `web` service runs `npm install` inside a Linux container on the bind-mounted `./frontend`, which overwrites host `node_modules` with linux-arm64 rolldown bindings. `npm test` on macOS then fails. CI is unaffected (fresh `npm ci`). | `docker-compose.yml` web service; `ls frontend/node_modules/@rolldown` | Use an anonymous volume for `/app/node_modules` in compose. |
| **B14** | Medium (security) | **The bucket is world-readable.** `minio-init` runs `mc anonymous set download` on the bucket. Originals, transcripts and frames are readable without presigning by anyone who can reach port 9000. Default credentials are hardcoded. | `docker-compose.yml` minio-init | Drop anonymous policy; presign only. |
| **B15** | Low | **Duplicate timeline jobs.** `finalize_if_complete` can run concurrently in two workers; the timeline idempotency key embeds `int(now.timestamp())`, so this enqueues two timeline jobs. | `index.py:320-328` | Key `timeline:{video}:{completed_at}`, or lock the video row. |
| **B16** | Low (quick start) | **The quick start fails on a fresh clone.** `.env.example` is gitignored, so `cp .env.example .env` fails. | `.gitignore` | Track it. |
| **B17** | Low | **The README makes an unverifiable reproduction claim.** "`make eval-suite SET=qvh_val` reproduces the tables" fails (missing YAMLs). | `Makefile`, `eval/experiments/` | Per-set variant lists. |
| **B18** | Low | **Concurrent leasers can overshoot the offline budget.** The budget subquery `count(*) WHERE status='running' AND priority<0` is unlocked, so it is soft. Document it as best-effort. | `jobs/queue.py:47-49` | Advisory lock or doc. |
| **B19** | Low (UX) | **Scores look like percentages but aren't.** `score*100` is a mixed, uncalibrated quantity shown as if it were a percentage-like confidence. | `frontend/src/components/ResultCard.tsx:54` | Show rank or a "match strength" band, or calibrate. |

**Unfinished work [F]:**
- The reranker fine-tuning loop has never been run.
- The QVH-train router (`qvh-v1`) was not trained (no artifact).
- The QVH corpus-scope run covers n=11.
- The planned "span refinement stage" (README limitations) does not exist.

---

## 5. AI/ML and retrieval quality assessment

### 5.1 Segmentation and temporal granularity: the binding constraint

**[F]** The retrieval unit is a 6–15 s segment that never crosses a 60 s chunk boundary (`pipeline/segment.py:26`, `pipeline/chunking.py`). **[F, §9.3]** On the persisted QVH val subset, the oracle best 10 s segment reaches R1@0.5 0.46 and R1@0.7 0.15. The system reaches 0.197 and 0.068, i.e. 43% and 45% of that ceiling. **[O]** No ranking improvement can exceed the ceiling, so *span refinement* is the highest-leverage ML change for grounding metrics.

**[O]** Chunk-bounded segments also split utterances and moments at 60 s edges. The README acknowledges this.

### 5.2 Frame sampling

**[F]** Sampling is 1 fps, with a phash change of ≥8 bits or 8 s max gap, and ≤3 mutually distinct keyframes per segment. **[O]** This suits slides and lectures. It is wrong for action and motion: phash is blind to small moving objects and camera-steady actions. **[H]** The visual "hub" collapse noted in the README (the end-credits card winning) is partly a max-pooling artifact. A segment's score is its single best frame, and distinctive frames such as title cards are global hubs. Hubness-reduction such as CSLS-style or query-bank normalization is a cheap test.

### 5.3 Text, OCR and ASR representation

- **[F]** bge-small passages are embedded from `context_text` (±15 words) and reranked with bge-reranker-base on transcript plus OCR. **[O]** These are reasonable, small and fast defaults.
- **[F]** The reranker never sees visual evidence and is fed only `speech_q` (`search/service.py:258`). **[O]** On visual queries, the hard category (18/41 human queries, MRR 0.33), the cross-encoder judges transcripts that don't describe the scene. That explains why rerank is a wash on the human set (−0.013, CI spans 0) but strong on the speech-heavy auto set (−0.209 without it).
- **[F]** OCR uses phash dedup, a confidence threshold and trigram tolerance. Well done for slides.

### 5.4 Multimodal embeddings, and why X-CLIP "failed"

**[F]** The temporal lane scores `get_text_features(query)` against `get_video_features(window)` (`ml/video.py:55-86`). In the installed transformers, `XCLIPModel.forward` adds **video-conditioned prompts** to the text embedding (`text_embeds = text_embeds + self.prompts_generator(text_embeds, img_features)`, `modeling_x_clip.py:1115`). `get_text_features` does not. **[O]** The decoupled dot-product the lane uses is therefore not the similarity X-CLIP was trained to produce. **[Unverified recollection]** `microsoft/xclip-base-patch32` was trained for Kinetics-400 action *classification* with short label prompts, not free-form caption retrieval. **[O]** The null result ("temporal lane is −0.02 MRR") is real for this configuration. It is **not** evidence that temporal modelling doesn't help; the experiment as run cannot distinguish "temporal doesn't help" from "wrong model and wrong scoring path". The SigLIP mean-pool control was a good idea, and on human queries it is exactly neutral (0.5056 vs 0.5056).

**[R]** If a temporal lane is kept, use a retrieval-trained video-text dual encoder (e.g. a ViCLIP/InternVideo-family or LanguageBind-family model; verify licenses and sizes). Evaluate it on an action-heavy split, not on lectures.

### 5.5 Score calibration and fusion

- **[F]** Weighted fusion min-max normalizes *within each lane's candidate list* (`search/fusion.py:18`). **[O]** That gives the top candidate of an irrelevant lane full credit (1.0·w). This is precisely the flaw the README attributes to RRF. With ≤40 candidates per vector lane (B1), min-max is also computed over a truncated, varying-length list.
- **[O]** The final score adds three heterogeneous quantities with hand-set coefficients 0.5/0.3/0.2 (`search/config.py:24`). None of the coefficients was tuned or reported.
- **[R]** Learn the fusion as a small calibrated model: logistic regression or LightGBM-LambdaRank over per-lane raw scores, ranks, a "lane returned anything above τ" indicator and query features. Train it on QVH *train* and evaluate on held-out data. This also subsumes the router.

### 5.6 Query understanding and routing

- **[F]** The heuristic router is ≈ fixed weights (Δ −0.003, `human_router_fixed` vs default). The regex cue lists are lecture- and QVH-flavoured (`search/planner.py:26-37`: "umbrella", "basketball", "court"). **[O]** Hand cues written while staring at eval queries are a leakage risk.
- **[F]** The learned router used 96 training queries and AUC on **23** holdout queries. **[O]** The AUC standard error at n=23 is roughly ±0.1, so the reported "visual 0.85" is weak evidence. Scaling weights by `p/max(p)` and hard-dropping lanes at p<0.15 is a reasonable design; dropping can only lose recall unless it saves meaningful latency, which nobody measured.
- **[O]** The router's practical value is **cost** (skip expensive lanes), not quality. Quality gains belong to fusion and reranking. Reframe the router as cost-aware selection and measure quality vs. lanes-run (the harness already records `lanes_per_query`).

### 5.7 Hard-negative mining and training methodology

- **[F]** The only mined negatives come from `human_temporal`, an experiment on the **test** set (`data/negatives/human_temporal.jsonl`). **[O]** Fine-tuning on these and evaluating on the human set would be direct leakage. QVH train (250 clips persisted, 7k+ queries available) is the correct source.
- **[O]** The "positive" is the max-IoU segment, which for 2 s windows may have low IoU. Positives need a minimum IoU or a text-presence check, otherwise the cross-encoder learns noise.

### 5.8 Ambiguous, compositional, temporal and multi-event queries

**[F]** The only compositional support is `X while Y` splitting into a speech query and a visual query, evaluated *independently*. There is no requirement that both hold in the same window. There is nothing for "after", "before", "then" or "the second time". **[O]** Fusion's additive scoring approximates OR, not AND. A segment strong in only one modality can win a two-condition query.

### 5.9 Which sophisticated components are justified by evidence?

| Component | Evidence | Verdict |
|---|---|---|
| Hybrid fusion vs dense text only | human: +0.20 MRR, CI excludes 0; QVH: MRR 0.835 vs 0.675, R1@0.5 0.197 vs 0.091 | **Justified** (keep) |
| SigLIP frame lane | human: −0.18 without it (sig.); auto: +0.10 *without* it (sig.) | **Justified, needs gating** |
| FTS lexical lane | auto: −0.11 without (sig.); human: −0.01 (ns) | **Justified** (cheap) |
| Cross-encoder rerank | auto: −0.21 without (sig.); human −0.013 (ns); QVH ΔMRR +0.002, R1@0.5 +0.008, latency ×6.6 p50 (198 vs 30 ms) | **Justified for speech; unjustified for visual queries / QVH** |
| OCR lane | human +0.022 *without* (ns); auto −0.014 (ns) | **Unproven**; keep for OCR-cued queries only |
| Heuristic router | −0.003 vs fixed (ns) | **Not justified**; collapse into fixed + learned fusion |
| Learned router | +0.008 (ns), n_train 96 | **Unproven** |
| BLIP captions | −0.03 (ns), most expensive stage | **Remove from default indexing** |
| X-CLIP temporal | QVH: +0.011 MRR, −0.046 R1@0.5; human −0.02 | **Not justified as configured** |
| Temporal window spans | QVH R1@0.7 0.068 → 0.015 | **Harmful** |

---

## 6. Systems engineering assessment

### 6.1 Measured vs hypothetical

**Measured [F]** (`docs/benchmarks/*.json`, M3 Pro):
- ASR at 8.8× realtime (CPU int8)
- SigLIP 19 ms per keyframe, OCR 128 ms, BLIP 334 ms
- Rerank 39 ms per query (MPS)
- Two workers beat three (7.6 vs 6.05 chunks/min)
- Isolation benchmark (n=1 run per layout)
- Search p50 ≈ 200–430 ms with rerank across the eval runs (sequential, single client)

**Not measured:** concurrent search load, p99, behaviour beyond ~3,000 segments, storage per hour, GPU utilization, indexing cost per hour, recall of the ANN index vs exact search.

### 6.2 Scaling projections

**[H, arithmetic only]** These assume ~360 segments/h, ~3 keyframes/segment and 450 X-CLIP windows/h.

| Library | Segments | Frames | Temporal rows | Likely first bottleneck |
|---|---|---|---|---|
| 10 h | 3.6k | ~11k | 9k | none; single-client latency dominated by rerank (on CPU) |
| 100 h | 36k | ~110k | 90k | **B1** (ef_search cap gets worse as the corpus grows); OCR trigram seq scan (B10) |
| 1,000 h | 360k | ~1.1M | 0.9M | ingest: 1,000 h ÷ (7.6 chunks/min ≈ 7.6 video-min/min) ≈ **5.5 days** on one M3 Pro; HNSW build and maintenance memory (768-d SigLIP ×1.1M ≈ 3.4 GB raw float32); event-loop blocking under concurrent users (B2); unbounded host cache (B6) |
| 10,000 h | 3.6M | ~11M | 9M | storage: web.mp4 at ~0.5–1 GB/h plus WAV at 115 MB/h retained **forever** (audio is never deleted) plus keyframes; HNSW on 11M×768 float32 ≈ 34 GB, which no longer fits RAM; needs `halfvec` or binary quantization and a coarse-to-fine index |

**[O]** This is exactly where an *efficiency* story becomes genuine rather than decorative. Segment-level coarse vectors (one per segment instead of three per frame) plus quantized storage plus on-demand fine compute is a defensible design at 1–10k hours.

### 6.3 Other systems observations

- **[F]** One job per worker process, with the GPU model loaded per process. GPU batching happens only within a chunk; there is no cross-chunk dynamic batching. **[O]** For SigLIP and bge that's fine. ASR dominates, and on CUDA, batched faster-whisper or a dedicated ASR worker would be the real throughput win.
- **[F]** Lane queries use 6 separate pooled sessions per search (`search/service.py:71`); the pool is 10+10 (`core/db.py:21`). **[H]** Four concurrent searches exhaust the pool.
- **[F]** `metric_samples` is append-only with no retention; it grows without bound.
- **[O]** The Postgres-for-everything choice is *correct* at this scale and well argued. Don't add a vector DB.

---

## 7. Software engineering and security assessment

**Strengths [F]:**
- Clear package layout (`api/jobs/pipeline/ml/search/datasets/eval`).
- A typed, frozen `SearchConfig` with validated overrides (`search/config.py:63`).
- Lazy model singletons; structured logging.
- ruff and format in CI; real-Postgres tests in CI.
- 64 backend tests, with the important ones on queue and recovery semantics.

**Weaknesses:**
- **[F]** No mypy or pyright; `Any` and untyped dicts flow through job payloads and report rows. *(Severity: medium.)*
- **[F]** Settings are read via a global `lru_cache`. `apply_overrides` mutates process settings for experiments (`eval/runner.py`), which is a shared-state hazard if experiments ever run concurrently.
- **[F]** `eval/` is large (≈1,700 lines including `web_review.py` 550, `real.py` 278, `auto_review.py` 165, `review.py` 118, `web_label.py` 120). The candidate-generation and review machinery for the circular "auto" set is a big surface for a dataset the README itself calls circular.
- **[F]** Security: no auth; a world-readable bucket (B14); default credentials; presigned PUT with no size or content-type enforcement (`api/routers/videos.py:72`); the `ALLOWED_EXT` check is by filename only. SQL f-strings use only internal values (`_filter`, `hnsw_index_sql` with operator-supplied `model_key`); there is no user-controlled injection path [F], but parametrize anyway. The `snippet_html` path is escaped before `<mark>` insertion (`search/service.py:311`), so `dangerouslySetInnerHTML` is safe [F].
- **[F]** Floating image tags (`pgvector:pg16`, `minio:latest`, `prometheus:latest`) undermine reproducibility. That matters for B1, because iterative scan availability depends on the pgvector version.
- **[F]** Model downloads are unpinned (HF revision not set). "Model versions" recorded in experiments are names, not revisions.

---

## 8. Product and frontend assessment

**What works [F]:**
- Example-query chips on an empty state.
- Skeleton loading, an error state with retry, and an empty state.
- Keyframe thumbnail per hit and timestamp chips.
- A "why?" panel with per-lane signals.
- A sticky player that seeks; URL-persisted ranking controls; a `/` shortcut.
- A library with live chunk progress; a video detail page with topic timeline, transcript and in-video search markers.
- Some ARIA labels and `aria-busy`.

**Gaps that matter (usability, not cosmetics):**
1. **First 30 seconds:** a new user faces an empty library and must upload and wait. **[R]** Ship a preloaded demo library (licensed clips) and a "try these" panel whose queries are *known to succeed and known to defeat keyword search*.
2. **Evidence is thin for visual matches.** The card shows the transcript snippet, which is often irrelevant for visual queries, plus a score. **[R]** For each hit, show *which* evidence matched: the matched frame (not the segment's first keyframe), the OCR line with the box highlighted (`ocr_boxes` are already stored), and the transcript words.
3. **Timestamp precision is invisible.** Playback starts at the segment start (≤15 s before the moment). **[R]** Seek to the refined span (see §12) and draw it on a mini-timeline in the card.
4. **No grouping by video** for library-scale queries, and no "more from this video".
5. **Ranking sliders** are a developer tool. Keep them behind a debug toggle; they confuse a product demo.
6. **The upload pipeline status** shows chunk stages, but nothing explains *when the video becomes searchable*. Show "searchable up to 12:00".
7. **Accessibility** has not been audited (keyboard navigation through results, focus management when the player opens, color-only lane encoding in `SignalChips`).

---

## 9. Benchmark and quantitative claims audit

### 9.1 Claim-by-claim

| README claim | Origin | Artifacts? | Reproducible? | Matches current code? | Verdict |
|---|---|---|---|---|---|
| Human set: default MRR 0.506, R@10 0.658 (n=41) | `eval/reports/human.json` @`4f16c7a` | yes (JSON, gitignored) | partially: needs the local videos (licenses "unverified"); LLM state unrecorded (B3) | 3 commits behind HEAD; B1 affects it | **Keep with caveats**: label it "tuned-on" (dev), not test |
| Dense-text-only −0.201 (sig.) | `human_text_only.json` | yes | as above | — | **Defensible**: the large effect survives caveats |
| −visual −0.182 (sig.), visual is the "only lane" for 14/41 | attribution in `human.json` | yes | yes | — | **Defensible** |
| Rerank / keyword / OCR / RRF / caption deltas on human | reports @`4f16c7a` | yes | yes | — | All CIs span 0 → report as "no detectable effect at n=41", not as rankings |
| Learned router +0.008 | `human_router_learned.json` @**`c5d5593`** vs default @`4f16c7a` | yes | — | **cross-commit comparison** | **Remove** or re-run at one commit |
| Temporal rows (−0.020, −0.041, +0.001) | reports @**`f78b680`** | yes | — | cross-commit | Re-run at one commit; reframe (see §5.4) |
| Lane table "temporal 0.00 / caption 0.00" | attribution | yes | — | — | **Misleading**: 0.00 because the lane *didn't run* (weight 0), not because it failed. Show "n/a". |
| "Some lane has it for 80%; fused 66%" | attribution | yes | — | — | **Good analysis**; but with B1, the per-lane top-10 is drawn from ≤40-row lists |
| Auto set results (n=119) | reports | yes | yes | — | README already labels it circular; **demote to a regression test** |
| "Weighted min-max replaced RRF: +0.05 MRR (sig.)" | an earlier run with captions on | **no current artifact** shows it | no | config no longer exists | **Remove or cite the experiment id** |
| ASR 8.8× RT, SigLIP 19 ms, OCR 128 ms, BLIP 334 ms, rerank 39 ms | `docs/benchmarks/models_m3pro.json` | yes | yes (script) | yes | **Keep**; add n and variance |
| Workers: 2 beat 3 | `workers_m3pro.json` | yes | single run | yes | **Keep as an anecdote**; needs repeats |
| Isolation 24.5 / 30.1 / 25.2 s | `isolation_m3pro.json` | yes | single run | yes | Keep; the README already says it's light load |
| "Long videos searchable within ~20 s" | none for long videos | **no** | — | probe is whole-file (B9) | **Remove** until measured on a 1–2 h, non-h264 video |
| Search p50 ≈ 300 ms (host) / 1.2 s (Docker) | eval latencies (sequential, debug on) | partially | — | B2 not reflected | Keep as "single-client"; add a concurrency test |
| Crash recovery with no duplicate rows | `backend/tests/test_recovery.py` | yes | yes (CI) | — | True for *crash*; **not** for a stall/zombie (B5) |
| "Every ranking default changed because a bootstrap said so" | human-set comparisons | — | — | — | **This is test-set tuning**; rephrase |
| QVH: "tooling, no numbers" (README) | — | **numbers exist** at HEAD (`qvh_val*.json`, n=132) | — | — | **Publish them with baselines** (§9.3) |

### 9.2 Methodological issues

1. **No dev/test split** on the human set; defaults selected on it. *(Optimistic bias.)*
2. **Multiple comparisons:** 12+ configurations vs one baseline at α=0.05 with no correction. Expect about one false "significant" result. Use Holm–Bonferroni, or pre-register the 3–4 comparisons that matter.
3. **The overlap metric is lenient:** any overlap *or* a hit start within ±3 s counts (`eval/metrics.py:14`). With 10–15 s segments and wide human windows, it rewards coarse localization. It's acceptable for "moment found" but must be paired with IoU.
4. **Scope:** human "dataset" scope means search within 9 videos. That isn't library-scale retrieval.
5. **n=41** gives an MRR SE of ≈0.07. Only effects ≳0.15 are detectable.
6. **Single runs** and no seeds for the stochastic parts (bootstrap aside); latency reported from 41 sequential queries.
7. **Leakage risks:** cue regexes authored alongside the eval queries; negatives mined from test; the `qvh_val_rerank_hn` spec does not constrain where its reranker's training negatives come from. Enforce "mine only from `split=train`" in code.
8. **The baselines are weak:** "dense text only" is the only external-style baseline. Missing: BM25-only, CLIP/SigLIP-only, a random/uniform baseline, a "whole clip" baseline, and a published specialised model (Moment-DETR / QD-DETR numbers quoted on the same split).

### 9.3 New trivial baselines computed in this audit (QVH val, persisted 150-clip subset)

Computed by a scratch script: pure arithmetic over `highlight_val_release.jsonl` filtered to `eval/subsets/qvh_val_150.txt`, using 152 queries. The system's n=132 is a subset, since some clips were unavailable, so the comparison is approximate.

| quantity | value |
|---|---|
| GT coverage of the 150 s clip | mean 28%, median 20%; 1.99 windows/query |
| **Random ranking of a 10 s grid, ±3 s overlap metric → expected MRR** | **0.578** |
| Random 10 s segment → R1@0.5 | 0.041 |
| **Oracle best 10 s grid segment → R1@0.5 / R1@0.7** | **0.461 / 0.151** |
| Predict whole clip → R1@0.5 | 0.086 |
| *ScenePeek default (`qvh_val.json`)* | *MRR 0.835, R1@0.5 0.197, R1@0.7 0.068, mAP 0.057* |
| *Dense text only* | *MRR 0.675, R1@0.5 0.091* |
| *Moment-DETR, val ([supplement](https://papers.neurips.cc/paper_files/paper/2021/file/62e0973455fd26eb03e91d5741a4a3bb-Supplemental.pdf))* | *R1@0.5 53.9, R1@0.7 34.8, mAP 32.2* |

**Interpretation [O]:**
- **MRR/R@k in single-video scope on QVH is nearly uninformative.** Random gets 0.58, and "visual lane hit@10 = 1.0" mostly reflects that 10 of ~15 segments cover the clip.
- **Lead QVH reporting with IoU metrics.** ScenePeek is a zero-shot, untrained-on-QVH, segment-indexed system. Moment-DETR is trained on QVH train. The honest framing is "zero-shot retrieval engine vs. supervised grounding model". The gap to the 0.46 segmentation oracle is the part ScenePeek can close.

### 9.4 What should stay on a resume *today*

Only the following:
- the queue and recovery design
- the measured per-stage costs
- "hybrid fusion improves hand-written-query MRR from 0.31 to 0.51 over dense-text retrieval (n=41, paired-bootstrap 95% CI on Δ [0.09, 0.32])"
- the null results on captions and X-CLIP, framed as disciplined experimentation

Nothing about the learned router, hard-negative training, or QVH until §16 is done.

---

## 10. Existing strengths worth preserving

1. **The Postgres queue** with SKIP LOCKED, heartbeats, a reaper, DB-clock `run_after` (a subtle bug the author found and fixed, `jobs/queue.py:111`), idempotency keys and backoff. It's a great interview topic; add fencing (B5) and it's excellent.
2. **The ASR checkpoint with model-name guard** (`pipeline/index.py:66-84`): it shows thinking about expensive-stage idempotency.
3. **The atomic per-chunk commit** that makes incremental searchability trivially consistent.
4. **`SearchConfig` + experiments + per-query rows + paired bootstrap + lane attribution.** This is the backbone of a credible research workflow; few student projects have it.
5. **Versioned embeddings with coexisting partial HNSW indexes.** Model lifecycle thinking.
6. **Priority bands plus a measured isolation benchmark**, once B4 is fixed.
7. **Honest negative results** (captions, X-CLIP) kept in the README.
8. **SigLIP tokenization done right** (`padding="max_length", max_length=64`, `ml/siglip.py:58`), a common silent bug that was avoided.

---

## 11. Overengineering and components worth removing or consolidating

| Component | Recommendation | Why |
|---|---|---|
| BLIP caption lane (indexing + backfill CLI + migration + column + HNSW) | **Remove from default ingestion**; keep the code behind a flag or delete | Measured negative; the most expensive per-image stage |
| X-CLIP temporal lane as configured | **Stop indexing by default**; replace with a retrieval-trained encoder *only if* a span-refinement experiment needs it | Null result, likely mis-scored |
| Heuristic router (regex cue multipliers) | **Collapse** into fixed weights + a learned fusion model | Indistinguishable from fixed; leakage risk |
| Auto-generated "real" eval pipeline (`eval/real.py`, `auto_review.py`, `review.py`, `web_review.py` ≈ 1,100 lines) | **Freeze**; keep only as a regression set | Circular by the author's own analysis |
| Ollama query decomposition (`ml/llm.py`) | **Off by default**; keep as an ablation | Nondeterministic, blocking, and measured nowhere as positive |
| `metric_samples` table + in-app percentile computation | Keep, but add retention | Duplicates Prometheus; fine for a demo |
| Prometheus + Grafana | Keep as optional | Reasonable; don't expand |
| Two config generations (`eval/configs/` vs `eval/experiments/`) | **Delete `eval/configs/`** if superseded | Two config systems confuse readers |

**[O]** The repo's risk is not too little sophistication but **too many half-validated lanes**. Each extra lane widens the ablation matrix and dilutes the story.

---

## 12. Technical differentiation opportunities

Prior-art notes are **[unverified recollection]** unless linked. Do a literature pass before claiming novelty. None of the ideas below is novel research; the value is in *rigorous engineering plus measurement in a real system*.

### D1. Coarse-to-fine temporal localization (**recommended core contribution**)

1. **Problem:** retrieval units cap IoU (oracle R1@0.7 = 0.15 at 10 s). Users get dropped up to 15 s before the moment.
2. **Why the existing approach falls short:** fixed segments trade recall against precision; supervised grounding models (Moment-DETR family) need training per domain and don't scale to libraries.
3. **Approach:**
   - *Stage 1:* unchanged segment retrieval, which gives high recall at about 10 s.
   - *Stage 2:* for the top-k (k≈10) segments, expand ±1 segment and score **dense 1 fps frames** (SigLIP image embeddings, cheap at 19 ms/frame and cacheable at index time) plus **word-level transcript windows** (word timings already stored) against the query.
   - *Stage 3:* extract a span from the per-second score curve: smoothed curve → threshold relative to the peak, max-sum subarray with a length prior, or a tiny learned boundary regressor (e.g. a 1-D conv or GBM on the per-second multimodal curve) trained on QVH train.
4. **Integration:** a new `search/refine.py` stage after rerank; a per-second signal table (`second_features(video_id, t, vec halfvec)`) or on-the-fly embedding from cached frames; `span_mode: refined`.
5. **Prior art:** proposal-free grounding and boundary regression (2D-TAN, Moment-DETR, QD-DETR), and the "zero-shot moment retrieval with CLIP" line. **Verify specific zero-shot QVH numbers** to set a fair comparison point.
6. **Why it impresses:** it turns a measured ceiling into a measured gain, with a clean before/after on a public benchmark, plus a latency budget (only the top-k get fine compute).
7. **Value:** precise seeks; that is the core product promise.
8. **Complexity:** medium (2–3 weeks).
9. **Evaluation:** QVH val R1@0.5/0.7/mAP (test via the Codalab server if feasible) vs the segment baseline, the oracle, and zero-shot CLIP-sliding-window baselines; latency added per query; ablate the per-modality curves.
10. **Risks:** QVH queries are visual-heavy, and audio/vlog speech helps less. Learned boundary models may overfit 250 train clips; mitigate by importing more of QVH train (7k queries).
11. **Worth it?** **Yes.** It is the highest expected gain per unit of complexity and is directly measurable.

### D2. Compute-aware cascaded retrieval (router reframed as a cost controller)

- **Problem:** every query runs every lane plus rerank (6.6× latency on QVH for ~0 gain).
- **Approach:** a learned predictor of "will lane X / reranking change the top-k?", trained from recorded experiments; choose the cheapest plan that keeps predicted quality. Report **quality vs. latency Pareto curves**.
- **Prior art:** cascade ranking, early exiting, query performance prediction (literature review required).
- **Value:** moderate quality and good latency. It reuses the existing router and attribution infrastructure.
- **Risks:** with only 4 cheap lanes, savings are small unless the cascade gates *rerank* and *fine localization* (D1).
- **Verdict:** worth it **as the cost half of D1** ("spend dense compute only when needed"), not standalone.

### D3. Evidence-grounded, compositional queries

- **Problem:** "mentions latency *while* the slide shows a diagram" is scored as OR.
- **Approach:** after parsing, require co-occurrence: score = soft-AND (e.g. min or a product of calibrated per-condition probabilities) over a shared window. "A then B" becomes span pairs with a gap prior. Return the evidence for each condition.
- **Value:** a strong demo differentiator that keyword or naive embeddings can't do.
- **Risks:** needs calibrated per-lane probabilities (§5.5), and parsing remains brittle. Needs its own eval set (~100 compositional queries, written *before* tuning).
- **Verdict:** a **P2 stretch** after D1, because calibrated scores from D1 and the learned fusion make it feasible.

### D4. Tiered index for 1–10k hours

- **Approach:** segment-level `halfvec`/binary-quantized coarse vectors with HNSW, plus exact rescoring on float vectors; frames only stored for top-k refinement.
- **Measure:** recall@k vs exact, memory, p95 latency at 100k / 1M / 10M synthetic-replicated vectors.
- **Verdict:** a good systems section **if** you actually run the scale benchmark (this is achievable on a laptop with synthetic replication). Otherwise skip.

### Explicitly not recommended

- LLM agents that "plan" searches; VLM captioning of every frame (cost); Kubernetes, microservices or a separate vector DB; a custom ANN index. None of these address a measured weakness.

---

## 13. Recommended final project vision

**What it is:** *ScenePeek: a local-first video moment search engine that returns precise, evidence-backed timestamps. It retrieves cheaply over a coarse multimodal index and spends dense compute only where the answer is.*

- **Who uses it:** students, researchers and teams with lecture, meeting, tutorial or field-footage libraries (10–1,000 h) who need *the exact moment* plus proof that it's the right one.
- **What it does particularly well:**
  - queries mixing speech, on-screen text and visuals, which keyword search can't do
  - precise seeks, which a naive embedding search returns at chunk granularity
  - offline operation on a laptop
- **What makes it different:**
  - measured coarse-to-fine localization with a cost model
  - transparent evidence per hit
  - full experiment provenance
- **Most impressive engineering contribution:** a crash-safe, priority-isolated, incremental indexing pipeline on one Postgres, with fencing and backpressure, measured under load.
- **Strongest ML contribution:** zero-shot multimodal retrieval plus span refinement that closes a measured fraction of the gap between segment retrieval and supervised grounding on QVHighlights, with honest baselines and the segmentation oracle.
- **Strongest systems contribution:** quality–latency–indexing-cost Pareto analysis; a tiered vector index measured at scale (stretch).
- **The 30-minute interview hook:** "Our MRR looked great until I computed that random ranking scored 0.58; the real ceiling was the 10-second segment, so I built a coarse-to-fine localizer, and here is the IoU curve and its latency cost."
- **The live demo:**
  - a library of ~20 h preloaded
  - a query that keyword search fails on → precise seek with highlighted evidence (frame, OCR box, transcript words)
  - a compositional query
  - upload a new video → searchable while still indexing
  - the System page under a concurrent load test
- **The repo in its first minute:**
  - a GIF
  - one honest results table (QVH IoU + human set) with baselines
  - an architecture diagram
  - "reproduce in 3 commands"

**Positioning choice [R]:** an *intelligent video retrieval system with a clearly defined efficiency angle* (the "combination" option), where the central contribution is localization quality per unit of compute. Pure "infra platform" positioning would overclaim at a 10–100 h scale, and pure "reasoning" positioning invites LLM comparisons the project can't win.

---

## 14. Prioritized improvement matrix

Effort: S ≤ 2 days, M ≈ 1 week, L ≈ 2–3 weeks.

| ID | Pri | Change | Evidence | Tech impact | Product impact | Interview value | Effort | Deps | Acceptance criteria | Main risk |
|---|---|---|---|---|---|---|---|---|---|---|
| P0-1 | P0 | Fix the ANN candidate cap: `SET LOCAL hnsw.ef_search`, iterative scan, exact scan for small filtered sets, pin the pgvector version, add a lane-size test | B1 | could change every number | better recall | high ("found an ANN recall bug") | S | — | lanes return `min(k, N)` rows; ANN recall@200 vs exact ≥0.95 reported | ranking shifts; all baselines must be re-run |
| P0-2 | P0 | Move `plan` and rerank off the event loop; bounded inference executor | B2 | concurrency | responsiveness | med | S | — | 8 concurrent clients: `/health` p99 < 50 ms; search p95 reported | — |
| P0-3 | P0 | LLM off by default; record the effective plan source and settings per experiment; fail on mismatch | B3 | reproducibility | — | med | S | — | experiment JSON contains `plan.source` per query | — |
| P0-4 | P0 | Fix priority-band overlap (band + seq) | B4 | correctness | long uploads | med | S | — | property test: any interactive job > any benchmark job | — |
| P0-5 | P0 | Job fencing + unique segment constraint + chunk row lock | B5 | integrity | — | high | S–M | — | new chaos test: stall (SIGSTOP) a worker past lease → no duplicates, no zombie completion | — |
| P0-6 | P0 | Track `.env.example`; compose node_modules volume; fix `eval-suite` per set; frozen migrations + `alembic upgrade` in CI; private bucket | B12–B17 | hygiene | onboarding | med | S | — | fresh-clone quick start works in CI (smoke job) | — |
| P1-1 | P1 | **Evaluation protocol v2:** dev/test splits (human set → expand to ≥150 queries written blind, split 50/50); QVH train/val discipline; random, BM25, SigLIP-only, dense-only and oracle baselines; Holm correction; single-commit suites; per-query plan source; mining restricted to `split=train` in code | §9 | credibility | — | **very high** | M | P0-1, P0-3 | `make bench` regenerates all README tables from one commit; no tuning on test | effort of writing queries |
| P1-2 | P1 | Publish QVH results with IoU metrics, baselines, oracle and Moment-DETR reference; demote MRR in single-video scope | §9.3 | credibility | — | very high | S | P1-1 | README table as in §16 | numbers look modest, so frame them honestly |
| P1-3 | P1 | **Coarse-to-fine span refinement (D1)** | §5.1 | core ML | precise seeks | **very high** | L | P1-1 | QVH val R1@0.5 ≥ +0.08 absolute over segment baseline (target; *not* a promise) at ≤ +100 ms p50 | per-second features cost storage; mitigate with on-demand compute |
| P1-4 | P1 | Learned, calibrated fusion (LTR over lane scores and ranks), replacing min-max + heuristic router + hand mix | §5.5–5.6 | quality | — | high | M | P1-1, QVH train import ≥2k queries | beats weighted fusion on held-out data with CI > 0, or is reported as a null | small training set |
| P1-5 | P1 | Evidence UI: matched frame, OCR box overlay, word highlights, refined-span mini-timeline, seek to refined start | §8 | — | **high** | high (demo) | M | P1-3 | usability test: 5 users find answer evidence without opening "why?" | — |
| P1-6 | P1 | Fast first-searchable for long videos (per-chunk extraction from the original; web transcode in parallel) | B9 | systems | big | high | M | P0-4 | 2 h HEVC upload: time to first searchable measured (target < 60 s) | codec seek edge cases |
| P1-7 | P1 | Remove captions and X-CLIP from default ingestion; quantify indexing cost per hour before/after | B11 | cost | faster indexing | med | S | — | `bench_models` and an indexing-throughput table (video-hours per wall-hour) | — |
| P2-1 | P2 | Compute-aware cascade (gate rerank and refinement by predicted benefit); Pareto plots | D2 | efficiency | latency | high | M | P1-3, P1-4 | Pareto curve; ≥40% compute cut at ≤1 pt R1@0.5 loss (target) | small gains |
| P2-2 | P2 | Compositional/sequential queries (soft-AND, A→B) + dedicated eval set | D3 | ML | demo wow | high | M–L | P1-4 | ≥100 blind-written compositional queries; Δ vs additive fusion with CI | parsing brittleness |
| P2-3 | P2 | Scale benchmark: 100k→10M vectors, halfvec/binary + rescoring, recall vs exact, memory, p95 | D4 | systems | — | high | M | P0-1 | published plot; no claims beyond measured sizes | laptop memory |
| P2-4 | P2 | Reranker fine-tune on QVH-train negatives (min-IoU positives) | §5.7 | ML | — | med | M | P1-1 | held-out Δ with CI; else documented null | overfitting |
| P2-5 | P2 | Retrieval-trained video-text encoder for motion queries, evaluated on an action subset | §5.4 | ML | action queries | med | M | P1-1 | beats the SigLIP mean-pool control on an action split or is dropped | model size/licence |
| P3-1 | P3 | Concurrency load test (locust/k6) + p50/p95/p99 under N users | §6 | systems | — | med | S | P0-2 | published table | — |
| P3-2 | P3 | mypy strict on `search/`, `jobs/`; typed job payloads | §7 | maintainability | — | low–med | S–M | — | CI gate | — |
| P3-3 | P3 | Preloaded demo library + guided first-run | §8 | — | high | med | S | P1-5 | — | licensing |
| P3-4 | P3 | Soft-delete + host cache GC + metric retention | B6 | ops | — | low | S | — | — | — |
| P3-5 | P3 | Accessibility pass (focus management, non-color lane encoding) | §8 | — | med | low | S | — | axe clean | — |
| Skip | — | Kubernetes, microservices, separate vector DB, LLM agents, VLM captioning every frame, a custom ANN library, more lanes | — | — | — | negative | — | — | — | — |

### Top five highest-leverage opportunities

1. **P1-1 + P1-2:** a held-out evaluation protocol with honest baselines and published QVH IoU numbers. It turns every future claim from "assertion" into "evidence".
2. **P1-3:** coarse-to-fine span refinement, which attacks the measured ceiling.
3. **P0-1:** the ANN candidate-cap fix. Cheap, possibly large, and a great debugging story.
4. **P1-5:** the evidence-grounded result UI, which makes the value obvious in 30 seconds.
5. **P0-5 + P1-6:** fencing plus fast first-searchable for long videos, which makes the systems story airtight and measurable.

---

## 15. Phased implementation roadmap

Estimates assume one engineer part-time (~15 h/week).

### Phase 1: Correctness and foundations (≈2 weeks)

- **Objectives:** make every number trustworthy and the repo cloneable.
- **Deliverables:** P0-1 to P0-6.
- **Code areas:** `search/candidates.py`, `search/service.py`, `ml/llm.py`, `core/config.py`, `jobs/queue.py`, `jobs/priority.py`, `pipeline/index.py`, `models/segment.py`, `backend/alembic/`, `docker-compose.yml`, `.gitignore`, `Makefile`, `.github/workflows/ci.yml`.
- **Tests:**
  - a lane-cardinality test
  - an `EXPLAIN` regression test (plan uses the intended index or exact scan)
  - a zombie-worker chaos test (SIGSTOP past lease)
  - a band-ordering property test
  - a fresh-clone smoke job in CI
  - an Alembic upgrade-from-zero test
- **Exit criteria:** all tests green in CI; re-run human, auto and QVH suites at one commit; a README diff explaining what changed and why.

### Phase 2: Evaluation protocol v2 (≈2–3 weeks)

- **Objectives:** a defensible benchmark.
- **Deliverables:**
  - expand the hand-written set to ≥150 queries over ≥20 licensed videos, written *before* looking at results; frozen dev/test split
  - import ≥2k QVH train queries (fetch rate permitting) and keep the 150-clip val frozen
  - baselines: random, whole-clip, BM25-only, dense-only, SigLIP-only, segmentation oracle, and literature references (val)
  - `make bench` produces every README table from one commit
  - Holm-corrected comparisons; a uniform report template including `lanes_per_query`, latency and indexing cost per hour
- **Acceptance:** README tables are regenerated by script with the commit SHA embedded; no default is chosen on test.
- **Exit:** a published "v1 baseline" tag.

### Phase 3: Core differentiation, coarse-to-fine localization (≈3–4 weeks)

- **Objectives:** close the measured gap to the segmentation oracle and beyond.
- **Deliverables:**
  - `search/refine.py`
  - per-second visual features (on-demand or cached)
  - word-window transcript scoring
  - curve-to-span extraction (heuristic first, then a learned boundary model on QVH train)
  - `span_mode: refined`
  - ablations: visual-only curve, speech-only curve, k ∈ {3, 5, 10, 20}, with and without the learned boundary model
- **Success criteria** (targets, to be validated):
  - R1@0.5 and R1@0.7 on QVH val (or test via Codalab) improve over the segment baseline with CI > 0
  - added p50 latency reported
  - human-set seek error (seconds from GT start) reduced
- **Exit:** a results table plus a design doc (`docs/design/refinement.md`).

### Phase 4: Learned fusion and cost-aware cascade (≈2–3 weeks)

- **Deliverables:** P1-4, P2-1; quality–latency Pareto figure.
- **Exit:** either a measured gain or a documented null. The heuristic router is removed either way.

### Phase 5: Product and demo polish (≈2 weeks, can overlap Phase 4)

- **Deliverables:** P1-5, P1-6, P1-7, P3-3, P3-5; a 2-minute demo video.
- **Acceptance:** a first-time user reaches a "wow" query in < 30 s on the preloaded library.

### Phase 6: Scale and presentation (≈2 weeks)

- **Deliverables:** P3-1 load test; indexing-cost table; optional P2-3 tiered-index scale benchmark; README rewrite (§17); design docs; a blog-style write-up.

**Minimum coherent set:** Phases 1, 2, 3 and 5 (~10–11 weeks part-time).
**Stretch:** Phase 4, P2-2 compositional search, P2-3 scale benchmark.

---

## 16. Evaluation and benchmarking strategy

**Datasets:**
1. **QVHighlights val (frozen 150 clips) / train (≥2k queries).** These are the public, visual-heavy grounding datasets. Report R1@0.5, R1@0.7, mAP@0.5, mAP@0.75 and avg mAP. Use the official eval script semantics where feasible. Note that the subset is not the full val. If possible, submit to the test server once, at the end.
2. **ScenePeek-Human v2 (≥150 queries, dev/test split).** These are lecture and talk-heavy with speech, OCR and multimodal content, which public benchmarks lack. Report hit@1/5/10, MRR, and **seek error** (|predicted start − GT start|, median and P90). Seek error is the product-relevant metric.
3. **Library-scale retrieval:** QVH val in `dataset` scope (all 150 clips, ~6 h) plus the human library. Report R@k for *finding the right clip and moment*.
4. **Optional:** Charades-STA or ActivityNet-Captions subsets for action-heavy generalization (verify licensing and fetchability).

**Baselines (mandatory):**
- random
- whole-clip
- BM25 over transcript+OCR
- dense text only
- SigLIP frames only
- a CLIP/SigLIP sliding-window zero-shot localizer (the natural competitor to D1)
- the segment-oracle ceiling
- published supervised numbers, clearly labelled as different-regime

**Ablations:** one-factor-at-a-time from the final system, at a single commit, on dev. Only the pre-registered final comparisons go on test.

**Statistics:**
- paired bootstrap (keep it) with 10k resamples for the headline
- Holm–Bonferroni across the reported comparisons
- report n and the CI next to every delta
- for latency, report repeated runs (≥5) and p50/p95/p99 under defined concurrency

**Cost axes:**
- indexing GPU/CPU-seconds per video-hour per stage
- storage bytes per video-hour per table and bucket
- query latency per stage

Plot quality vs. indexing cost, and quality vs. query latency.

**Failure analysis:** a per-category confusion table (speech / visual / OCR / compositional) and 10 annotated failure cases with root cause (ASR error, OCR noise, hub frame, boundary error, routing).

**Reproducibility:**
- pinned container digests and HF model revisions
- a dataset manifest with checksums (clip IDs, availability date)
- `make bench`
- JSON reports committed (not gitignored) under `eval/results/` for headline runs

---

## 17. Portfolio and demonstration strategy

**README structure:**
1. A one-line value proposition and GIF.
2. "What it does that keyword/embedding search can't": three query examples with screenshots.
3. **The results table**: QVH IoU with baselines and oracle; human-set seek error and hit@k; latency and indexing cost.
4. Architecture diagram (ingestion, query cascade).
5. "How localization works": a coarse-to-fine figure with the per-second score curve.
6. Design decisions and trade-offs (keep the existing section; it's good).
7. Limitations and negative results (keep).
8. Reproduce: 3 commands.

**Figures:**
- quality vs. latency Pareto
- R1@IoU vs. k (refinement budget)
- per-second evidence curves for 3 example queries
- indexing-cost breakdown per stage
- isolation benchmark timeline

**Demo video (≤2 min):**
1. Hook: a query that keyword search misses.
2. Precise seek with evidence.
3. Compositional query.
4. Upload, then search while it's still indexing.
5. A worker is killed and the system recovers.
6. The results chart.

**Design docs** (`docs/design/`): job queue and fencing; versioned embeddings; evaluation protocol; refinement stage; cascade.

**Resume bullets.**

*Supported today:*
- "Built a multimodal video moment search engine (Whisper, SigLIP, OCR, hybrid pgvector/FTS retrieval, cross-encoder reranking) on a crash-safe Postgres job queue with heartbeats, lease reaping, ASR checkpointing and priority-band workload isolation."
- "Designed a recorded-experiment harness (full config provenance, paired-bootstrap CIs, lane attribution). Hybrid fusion raised MRR on hand-written queries from 0.31 to 0.51 vs dense-text retrieval (n=41); two candidate modalities were measured as non-improving and removed from ranking."

*Aspirational (only after measurement):*
- "Coarse-to-fine temporal localization improved QVHighlights R1@0.7 from X to Y at +Z ms…"
- "Cut indexing cost per video-hour by N% by…"
- "Sustained P concurrent users at p95 Q ms."

**Interview topics to prepare:**
- SKIP LOCKED vs advisory locks, and fencing tokens
- why min-max fusion has the same flaw as RRF, and how a calibrated LTR fixes it
- HNSW ef_search and filtered ANN
- why MRR was misleading on QVH (the random-baseline computation)
- the segmentation ceiling
- X-CLIP scoring-path mismatch
- test-set tuning and how you fixed it
- Postgres-for-everything trade-offs at 10k hours

---

## 18. Open questions, limitations and assumptions

- **DB-backed tests were not run locally** (Docker down). CI status was not checked via the GitHub API.
- **B1's practical magnitude is unverified.** The effect depends on the Postgres plan chosen per query and the installed pgvector version. Run `EXPLAIN (ANALYZE, BUFFERS)` for the text, visual and temporal lanes in `dataset` and `video` scopes.
- **H2 (partial expression index use):** asyncpg prepared statements may switch to generic plans in which a parameterized `model_key` cannot prove the partial-index predicate. Verify with `EXPLAIN` after 6+ executions.
- **The §9.3 baselines use a uniform 10 s grid**, not the system's actual 6–15 s speech-snapped segments, and 152 vs 132 queries. Treat them as approximate.
- **Literature numbers:** only Moment-DETR's val figures were checked (one source). Other prior-art mentions are recollection and need a proper literature review before any novelty claim.
- **Licensing:** `eval/real/human.yaml` marks every source video "unverified". Resolve this before publishing the dataset or a hosted demo.
- **Hardware:** all measurements come from one M3 Pro; CUDA numbers don't exist yet.
- **Assumption:** student budget, i.e. laptop plus free Colab/Kaggle T4. All recommendations fit within it.

---

## 19. Final recommendations and direct answers

**How impressive is ScenePeek today, on verified evidence?**
Strong for a student project *as engineering*: a correct queue and recovery design, provenance-tracked experiments and honest negative results put it well above typical portfolios. *As a retrieval system* the evidence is currently weak. The headline evaluation is 41 queries tuned on themselves. The public-benchmark run (QVH) sits near trivial baselines on MRR and at 0.20 R1@0.5, and its results aren't published. The candidate generation probably has an ANN recall bug underneath every number. A sharp interviewer would find two of these three within 15 minutes.

**Three biggest weaknesses:**
1. No held-out, baseline-anchored evaluation: test-set tuning, no random or oracle baselines, cross-commit comparisons, and the QVH results unpublished.
2. Retrieval-unit granularity caps localization quality (oracle R1@0.7 = 0.15), and nothing addresses it.
3. Correctness gaps in the infrastructure under the headline claims: the HNSW ef_search cap, a blocking event loop, LLM nondeterminism, no job fencing, overlapping priority bands.

**Three strongest existing accomplishments:**
1. The Postgres job system: SKIP LOCKED, heartbeats, reaper, DB-clock scheduling, ASR checkpoints, priority isolation with a benchmark.
2. The experiment infrastructure: SearchConfig snapshots, per-query rows, paired bootstrap, lane attribution and the "ceiling vs fused" analysis.
3. Disciplined, documented negative results (captions, X-CLIP) and versioned-embedding model lifecycle.

**If only three major improvements:**
1. Evaluation protocol v2 with published QVH IoU results (P1-1 and P1-2, after the P0 fixes).
2. Coarse-to-fine span refinement (P1-3).
3. The evidence-grounded result UI with precise seeking (P1-5).

**The single most promising technical direction:** *query-adaptive coarse-to-fine temporal localization*. Retrieve segments cheaply, then spend dense multimodal compute only on the top-k to produce tight, evidence-backed spans, and measure quality per unit of compute.

**Avoid spending time on:**
- more lanes or captioners
- LLM query agents
- Kubernetes, microservices or a separate vector DB
- expanding the circular auto-generated set
- the heuristic regex router
- Grafana polish
- reranker fine-tuning before a train/test protocol exists

**Immediate next engineering task:** P0-1. Add `SET LOCAL hnsw.ef_search` / `hnsw.iterative_scan` (after confirming the pgvector version) plus a lane-cardinality test, verify with `EXPLAIN ANALYZE` on the human and QVH scopes, then re-run the three suites at a single commit. Do P0-2 and P0-3 in the same week, because they also change what the numbers mean.

**Good vs. exceptional finished version:**
- *Good:* a clean, polished multimodal search app with a README full of ablations.
- *Exceptional:* a system that
  - identifies its own bottleneck with a computed ceiling
  - removes it with a well-engineered stage
  - proves the gain on a public benchmark against honest baselines with held-out data and confidence intervals
  - reports what that gain costs in latency and indexing compute
  - lets a viewer *see* the evidence for every answer in a 30-second demo

The difference isn't more features; it is that every claim is falsifiable and has survived the attempt.
