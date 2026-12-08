# Phase 0: engineering foundations (2026-12-07)

This report follows [`FLAGSHIP_AUDIT.md`](FLAGSHIP_AUDIT.md). Each statement is tagged:
- **[measured]:** a number produced in this phase, with the artifact named.
- **[verified]:** reproduced by a test or by reading the code.
- **[hypothesis]:** not tested.

## 1. Verdict

- **The foundation is now trustworthy for measurement.**
  - The pre-fix code, run on a freshly rebuilt index, reproduces the 2026-09 numbers (§5).
  - Every correctness fix leaves ranking metrics unchanged on both dev sets.
  - The new metric implementation matches the official QVHighlights code.
  - Comparisons are guarded and corrected for multiple tests.
- **What the measurements show is unflattering.**
  - On QVHighlights the system beats random and BM25, but **not "predict the whole clip"** on mAP.
  - It reaches less than half of what its own segmentation allows.
- **The highest-leverage next step is clear and cheap [measured, dev only].** Scoring the query against per-second SigLIP frames, with a trivial span extractor, raises R1@0.7 from 0.068 to 0.42 and mAP from 0.054 to 0.35. The models are unchanged and there is no training.

## 2. Changes and rationale (audit IDs)

| commit | change | why |
|---|---|---|
| 9a759d9 | MinIO replaced by SeaweedFS (S3 API); images pinned; private bucket with CORS scoped to the app origins | The MinIO images were withdrawn, so the stack could not start. The bucket was world-readable (B14). |
| 61eddd8, ef6e9df | Local dataset paths are resolved against the repo root. The `.gitignore` rule `models/` is anchored. | An unanchored rule hid `scenepeek/models/{embedding,training_example}.py`, so **HEAD was not importable from a clean clone** (new finding). |
| b020103 | `SET LOCAL hnsw.ef_search = rows` plus `iterative_scan = strict_order` per lane | B1 |
| 480a226 | Inference runs on one dedicated thread and blocking I/O goes through `to_thread`. Ollama is opt-in. `complete_upload` is idempotent. | B2, B3, B7 |
| 306cf8c | Migrations frozen as explicit DDL (byte-identical schema dump). Drift and round-trip tests added. | B12 |
| 9896358 | Every authoritative write (probe, extract, index, temporal, timeline, fetch, completion, retry, dead) is **fenced** on `(locked_by, attempts)` under `FOR UPDATE`. A heartbeat that loses the lease aborts the job. Segments are unique per chunk (0007). Timeline jobs are deduplicated. | B5, B15. Stale workers previously could still write intermediate results, not only completions. |
| 910561b | Priority bands 10⁶ apart, chunk offset clamped to W/4. Migration 0008 rescales existing rows. | B4 |
| efe0112 | The OCR lane uses `<%`, so the GIN trigram index applies. Caption and temporal lanes are not indexed while their weight is 0. Keyframes are copied locally instead of re-downloaded. | B10, B11, B8 |
| dd4dbbb | AP replaced by the official VOC-2011 interpolated, greedy-matched AP | v1 AP was non-interpolated (new finding) |
| 40957f1 | Provenance in every report. `eval compare` refuses non-comparable pairs. Bootstrap p-values plus Holm. Evaluations refuse an unrequested LLM. | evaluation trust |
| 58f55f1 | Baselines; dev/held-out roles; sealed held-out split; `make bench`; per-set `eval-suite` variants; 2026-09 reports archived | B17, evaluation trust |
| fe1db85 | Score shown raw, not as a pseudo-percentage | B19 |
| dc04ea4, 33e7697 | Per-group deltas marked exploratory. README results replaced. Random QVH imports cannot sample sealed clips. | evaluation trust |

## 3. Decisions and tradeoffs

- **Fencing granularity.**
  - Each write transaction checks the lease and locks the job row. That costs one extra indexed `SELECT ... FOR UPDATE` per write; the alternatives were fencing only the final `complete` or adding version columns to every table.
  - A stale worker can still burn compute until its next heartbeat or write, but it can no longer change state.
- **Frozen migrations.** The baseline is a reviewed `pg_dump` with dimension placeholders, not a regenerated autogenerate. Old revisions 0002–0006 became no-ops, so existing databases upgrade without change, and that was verified on the live database: 0006 → 0008 with its data intact.
- **Object storage.** SeaweedFS is a single container that speaks S3. Production would use real S3 or R2, so no client code changed.
- **Exact scans instead of a tuned index.** With per-video filters the planner already chooses exact scans. `ef_search = rows` costs nothing there and fixes the unfiltered case.
- **Held-out split.**
  - New held-out data was drawn rather than relabelling seen data: 150 val clips disjoint from dev and train, seeded, with the file hash recorded.
  - The human set **stays dev**. It cannot become held-out by repartitioning, because defaults were chosen on it.
- **Not done, on purpose.**
  - **B6** (delete vs in-flight jobs): fencing now makes the orphaned writes fail. A proper fix is tombstones plus job cancellation [hypothesis: low frequency in practice].
  - **B18** (budget overshoot): documented in the audit; it needs advisory locks and is not on a measured critical path.
  - **H2:** out of scope.

## 4. Audit findings: verified and disproven

- **Verified:**
  - **B1:** unfiltered LIMIT 200 returned 40 rows (a test reproduces it, and it was measured on the real index, §5).
  - **B2:** a 0.40 s event-loop stall, reproduced by a test.
  - **B3, B4, B5:** each reproduced by a test.
  - **B7, B8, B11, B12, B13, B14, B15:** confirmed.
  - **B10:** confirmed with EXPLAIN.
- **Disproven:** **B16**. `.env.example` was tracked; only the quick start's S3 comment needed updating.
- **Partly right.** B1 is real but **did not affect any evaluation number**. Both eval scopes filter to a handful of videos, and for those the planner uses exact scans [measured, `eval/results/phase0/lane_depth_*.json`].
- **Claim not re-measured:** B9 (time-to-first-segment for long videos). The README now says it is unmeasured.
- **New findings:**
  - the gitignore rule above, which made HEAD unimportable from a clean clone;
  - non-interpolated AP;
  - Ollama on the dev machine would have silently rewritten evaluation queries under the old defaults: B3 was live, not hypothetical.

## 5. Before/after measurements [measured]

The index was rebuilt from scratch: 139 videos, 4,488 segments, 12,791 frames. 20 of the 150 dev QVH clips have been deleted or made private on YouTube, which leaves 130 clips and 132 queries. That is the same n as in 2026-09.

**The pre-fix code (ef6e9df) on the rebuilt index reproduces history:**
- human MRR 0.506 (2026-09: 0.5056);
- QVH MRR 0.842 (0.835), R1@0.5 0.189 (0.197), R1@0.7 0.068 (0.068).

The small QVH differences are attributable to the re-index.

| spec | before (ef6e9df) | after (491b5aa) |
|---|---|---|
| human (MRR / hit@1 / hit@10) | 0.506 / 0.415 / 0.658 | identical |
| human no-visual, text-only, SigLIP-only, no-rerank | 0.323, 0.305, 0.429, 0.492 | identical |
| qvh_val (R1@.5 / R1@.7 / mAP) | 0.189 / 0.068 / 0.054 | identical |
| qvh text-only, SigLIP-only, no-rerank (mAP) | 0.027, 0.045, 0.051 | identical |
| latency p50, human default | 301 ms | 277 ms |
| latency p50, qvh default | 97 ms | 104 ms |

Each before/after pair was measured once on one machine, so the latency differences are within noise.

**Separating the effects:**
- **The metric change has no effect on these rankings.** Rescoring the same hits with v1 and the official AP gives identical numbers to four decimals, because the system almost never places two IoU ≥ 0.5 hits in its top 10 (`phase0/rescore.json`). v1 was wrong in principle (0.583 vs 0.667 on a constructed case) but immaterial here.
- **ANN depth (B1) has no effect on the evaluations.** The eval scopes use exact scans before and after the fix. For an unfiltered library search, the text lane returned **40.0 of 200 candidates (recall@200 0.20) before and 200 of 200 (1.00) after**; top-10 recall was 0.995 before (`lane_depth_human_unfiltered.json`). The fix matters for product search over a large library, not for the reported numbers.
- **No real improvement to retrieval quality was made in Phase 0, and none was claimed.**

## 6. Corrected baseline (dev sets, commit 491b5aa) [measured]

These are the tables in the README (`eval/results/491b5aa/*/compare.md`). For QVH dev (n=132), the deltas below are vs the default. Paired bootstrap, Holm-corrected over 28 deltas.

| | R1@0.5 | R1@0.7 | mAP |
|---|---|---|---|
| default | 0.189 | 0.068 | 0.054 |
| random segments | 0.037* | 0.011 | 0.023* |
| BM25 | 0.053* | 0.008 | 0.022* |
| whole clip | 0.083 (n.s. after Holm) | 0.076 | **0.067 (n.s.)** |
| oracle over indexed segments | 0.462* | 0.144 | 0.113* |

- **Overlap-MRR is uninformative at video scope:** random scores 0.58 and whole clip scores 1.0.
- **Human set (n=41):**
  - removing the visual lane: −0.18 MRR, significant;
  - text-only: −0.20, significant;
  - the default's lead over BM25: +0.14, **not significant** after Holm.

## 7. Evaluation methodology (v2)

[`eval/PROTOCOL.md`](../eval/PROTOCOL.md) sets the rules, and the tooling enforces them:
- **Metric version 2:** matches the official QVHighlights code on 400 cases (`backend/tests/test_metrics_official.py`).
- **Provenance:** git SHA and dirty flag, runtime versions, Postgres/pgvector versions, dataset and index fingerprints, the effective LLM state, and per-query plan source and lane sizes.
- **Comparability guard:** refuses pairs whose dataset, index, metric version or scope differ.
- **Statistics:** Holm correction; per-group deltas are labelled exploratory.
- **Baselines:** reported with every system number.
- **Roles:**
  - dev: human-41 and the QVH 150-clip subset;
  - **sealed held-out:** 150 different val clips (154 queries), never fetched;
  - train: QVH train.
- **`make bench`:** runs only at a clean commit and writes to `eval/results/<sha>/`.
- **History:** the 2026-09 reports are archived and marked non-comparable.

## 8. Phase 1 feasibility [measured on dev; annotations-only parts also on train]

**Ceilings** (`eval/results/phase1/oracle.json`, annotations only, train n=7,218 and dev agree). These are best-case scores for each layout:

| layout | windows/clip | R1@0.5 | R1@0.7 | mAP |
|---|---|---|---|---|
| ~10 s grid (today's unit) | 15 | 0.41 | 0.16 | 0.10 |
| 2 s fixed (finer is *worse*) | 75 | 0.16 | 0.09 | 0.04 |
| 20 s at 75 % overlap | 27 | 0.75 | 0.53 | 0.34 |
| multi-scale 10/20/40 at 50 % | 50 | 0.92 | 0.73 | 0.49 |

**Realised, zero-shot** (`dense_siglip.json`):
- The setup: per-second SigLIP frames (150 per clip vs 43 indexed), the cached model, about 2.1 s of embedding per 150 s clip on MPS.
- The grid of 5 layouts × 3 scorers plus 3 span extractors was declared in advance, and every variant is reported.

| method (n=132) | R1@0.5 | R1@0.7 | mAP |
|---|---|---|---|
| system today | 0.189 | 0.068 | 0.054 |
| 10 s windows, mean score (today's unit, dense frames) | 0.227 | 0.083 | 0.073 |
| 20 s windows at 75 %, mean | 0.538 | 0.341 | 0.239 |
| multi-scale 10/20/40, inside−outside contrast | 0.402 | 0.189 | 0.220 |
| **peak-span** (smooth the curve, grow around peaks to 50 % of peak−median) | **0.568** | **0.424** | **0.352** |

- **Controls** (`dense_siglip_controls.json`):
  - the same extractors fed *another clip's query* score R1@0.5 0.05–0.11;
  - fed random scores, they score 0.01–0.10.
  - **The gain is query-conditioned, not a length prior.**
- **All deltas vs the 10 s-window analogue:** Holm-adjusted p < 0.001 for peak-span and 20 s windows on all three metrics.

**Caveats:**
- These are dev numbers.
- The span threshold (δ) was one of three pre-declared values chosen on dev; all three are within 0.02 R1@0.5 of each other except δ=0.25.
- n=132 gives about ±0.09 CI on R1.
- SigLIP's pretraining data is unknown, so contamination with YouTube QVH clips cannot be ruled out [hypothesis].
- The human set (lectures, films, corpus scope) was not tested.

**Answer to "is dense indexing sufficient before hierarchical indexing?"**
- *Dense per-second frame scoring plus a span extractor* already beats the current index's own ceiling. On these clips it needs no hierarchy: 150 vectors per 150 s clip are cheap to score exactly.
- Multi-scale windows ranked naïvely do worse than a curve-based extractor. Mixed-length window scores are length-biased, as expected.
- Hierarchy (coarse retrieval, then dense localisation) is warranted for *corpus* scope, where scoring every second of a library per query is the cost [hypothesis; not measured].

## 9. Limitations and blockers

- **Dev only so far.** The sealed held-out set was not touched. Confirming the Phase 1 result needs its pre-registration (below), fetching 150 clips, and indexing them.
- 20 of the 150 dev clips are gone from YouTube, and the held-out set will lose a similar share.
- **QVH train clips are not fetched**, so nothing has been fit yet. About 250 clips is roughly 2–3 GB of downloads, which needs approval.
- Latency numbers come from one machine with single runs.
- B6, B9 and B18 are open (§3, §4).
- `~/.cache/scenepeek` holds 6.6 GB of stale caches keyed by deleted video ids. It was not deleted.
- The pre-migration database dump is in the session scratchpad (`pre_migrate.dump`, 62 MB) and is not durable.

## 10. Recommended next direction

1. **Phase 1 proper: dense frame localisation as a second stage.**
   - Retrieval stays as it is (segments → candidate videos).
   - For the top videos, score per-second SigLIP embeddings and extract spans with the peak-span method.
   - Store per-second embeddings (about 4× today's frames per video at 1 fps; frame sampling is already 1 fps in extract, but only keyframes are embedded).
   - No new model and no hierarchy beyond what retrieval already is.
2. **Pre-register and unseal once.** Compare the default with the dense second stage on `qvh_val_heldout` (R1@0.5, R1@0.7, mAP; Holm; a win requires adjusted p < 0.05 on mAP), and log it in PROTOCOL.md.
3. **Fit on train, with approval to fetch the clips:** the span threshold, smoothing, and fusion of the text lanes into the per-second curve, for speech-heavy queries.
4. **Then corpus scope:** measure whether coarse retrieval loses the right video before dense localisation runs. That number decides whether hierarchical indexing is needed.

## 11. Commits

22 commits on `main` from `e640c0a` (the audit) to this report; nothing pushed (`main` is 23 commits ahead of `origin/main`). Backend tests: 593 pass. Frontend lint, tests and build: OK.
