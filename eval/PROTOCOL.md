# Evaluation protocol (v2, 2026-12-07)

The rules every number in this repo is held to. The tooling enforces the mechanical parts.

## Partitions

| Partition | Data | Role | What it may be used for |
|---|---|---|---|
| `human` | 41 hand-written queries over 9 videos (`eval/real/human.yaml`) | **dev** | Debugging, ablations, choosing defaults. Every ranking default so far was chosen on it, so it is *not* a test set. Its DB split is named `test` for historical reasons only. |
| `qvh_val` | QVHighlights val, the 150 clips in `eval/subsets/qvh_val_150.txt` (152 queries) | **dev** | The same. Its results were inspected in 2026-09 and in the 2026-12 audit. |
| `qvh_val_heldout` | QVHighlights val, 150 *other* clips in `eval/subsets/qvh_val_heldout_150.txt` (154 queries) | **held-out (sealed)** | Only pre-registered final comparisons. Never fetched or evaluated before Phase 0. |
| `qvh_train` | QVHighlights train (`eval/subsets/qvh_train_250.txt`; up to 7k queries available) | **train** | Anything that is fit: thresholds, boundary models, fusion weights, mined negatives. |

**Held-out seal.** The list was drawn with `random.Random("scenepeek-heldout-v1")` from the 1,369 val clips outside the dev 150, excluding all train clips. Its file sha256 is `3dcca9639762903fb7d8d4b0427f4ca0c4901c703df210f4fbf41671a1bffad8`.
- A spec with `role: heldout` refuses to run without `--unseal-heldout`.
- Before unsealing, write the comparison down in this file: which systems, which metrics, and what counts as a win. Each unsealing gets an entry in the log below.
- A held-out set that is evaluated repeatedly while you iterate becomes dev. When that happens, draw a new one.

Re-partitioning the human set or the dev clips would not make them held-out: they have already been looked at. A genuinely held-out *human* set needs new queries written blind, before any system output is seen.

## Metrics

- **Temporal grounding (QVHighlights):**
  - R1@0.5 and R1@0.7: top-1 IoU against the best-matching GT window.
  - mAP over IoU 0.5:0.05:0.95, plus mAP@0.5 and mAP@0.75, over the top 10 predictions.
  - These are identical to the official `moment_detr/standalone_eval`, pinned by `backend/tests/test_metrics_official.py` (400 cases scored by the official code). This is metric version 2. Version 1 (reports up to 2026-09) used non-interpolated AP, which is biased low.
  - Our numbers are on a 150-clip subset, not the full val (1,550 queries). Compare them with published numbers only as "different regime" context.
- **Moment found (human set):** hit@k, MRR and nDCG under the lenient overlap rule: any overlap, or a start within ±3 s. It rewards coarse localization, so always report it together with an IoU metric. Single-video scope on 150 s QVH clips makes it nearly uninformative, because a random ranking scores MRR ≈ 0.6.

## Baselines (always reported with a system number)

`scenepeek eval baselines -c <spec>` runs on the same queries and indexed segments, through the same scorer:
- **random:** expectation over 200 permutations.
- **whole_clip:** video scope only.
- **oracle_segment:** the best possible ranking of the indexed segments, i.e. the ceiling that segmentation imposes.
- **bm25:** over transcript plus OCR.

System variants `*_text_only` (dense text) and `*_siglip_only` (frames only, no rerank) are the learned single-modality baselines.

## Comparisons

- **Provenance.** Each report records:
  - git SHA and dirty flag
  - package, Postgres and pgvector versions
  - the effective LLM state and each query's plan source
  - per-lane candidate counts
  - a dataset fingerprint and an index fingerprint
  - the metric version
- **Guard.** `eval compare` refuses a pair whose dataset, indexed content, metric version or spec scope differ, or that has no provenance. Every pre-v2 report lacks it. A code difference is allowed but printed as the treatment.
- **Statistics.** Paired bootstrap (10k resamples) gives a 95% CI and a p-value per delta. Holm–Bonferroni is applied across every delta in one comparison, and a delta is significant only if the adjusted p < 0.05.
- **Same commit.** `make bench SET=qvh_val|human` runs the fixed suite and baselines at one clean commit into `eval/results/<sha>/`. Results there are committed; `eval/reports/` is scratch.
- **No unrequested LLM.** An evaluation refuses to start if a live Ollama server would rewrite queries that the spec did not ask to rewrite.

## Historical results

Every report from 2026-09 is archived in `eval/results/historical/`: a tarball plus `index.json`. Those reports predate the following and are therefore not directly comparable with v2 numbers:
- the HNSW candidate-cap fix
- the official AP
- provenance
- the index rebuild

## Pre-registrations

The held-out set supports a few pre-registered unsealings, each logged below. It does not support iteration. The analysis code for each is committed together with its entry, and it does not change afterwards.

### Pre-registration 1 (2026-12-07): dense per-second frame localisation

Written before any held-out clip was fetched. Results of the method are known on dev only: dev mAP 0.352 vs 0.054 (`eval/results/phase1/`).

- **Data:**
  - Every `qvh_val_heldout` query whose clip could be fetched and indexed.
  - Clips that are unavailable are excluded from both arms, and their count is reported.
  - Held-out clips are fetched and indexed by the standard pipeline at the commit of this entry (default settings).
- **Arm A (system):** `scenepeek eval run -c eval/experiments/qvh_val_heldout.yaml --unseal-heldout`, the default `SearchConfig`, video scope.
- **Arm B (dense peak-span):** `scripts/phase1_dense_siglip.py --subset heldout --unseal-heldout`, method `peak-span/d=0.5`, unchanged from dev:
  - SigLIP image embeddings of 1 fps frames of the whole clip (480 px), dot product with the SigLIP text embedding of the query;
  - Gaussian smoothing with σ = 1 s (7 taps);
  - a span is grown around every local maximum while the curve stays ≥ peak − 0.5·(peak − median);
  - spans are ranked by mean-inside minus mean-outside similarity, NMS at IoU 0.7, top 10.
  - δ = 0.5 was the best of three pre-declared values on dev; the other two were within 0.015 R1@0.5.
- **Analysis:** `scripts/heldout_prereg1.py`, paired by query id.
  - Primary: Δ mAP (B − A). Secondary: Δ R1@0.5 and Δ R1@0.7.
  - Paired bootstrap, 10k resamples, seed 0, with Holm over the three.
- **Success criterion:** Δ mAP > 0 with Holm-adjusted p < 0.05.
  - If it holds, B's method becomes the within-video localiser of the search pipeline. Its integrated implementation must then reproduce B's dev numbers within ±0.01 mAP before replacing the segment spans.
  - If it fails, B is not integrated on this evidence.
- **Descriptive only (no claims):**
  - the other variants of the dense grid;
  - the system baselines (random, whole clip, segment oracle, BM25);
  - the dev → held-out change for B (generalisation gap).
- **One run.** The results are committed whatever they are.
- **Deviations (logged as they happen):**
  - 2026-12-08: Docker Desktop crashed mid-indexing. Held-out indexing resumed on workers at a9a6592 instead of 9906751. The changes between the two that affect indexing are none: scratch cleanup after finalize, and `dense_frames` (off by default). Arm B computes its own embeddings either way.
  - The integration criterion was checked on dev before unsealing: integrated mAP 0.355 vs script 0.352 (±0.01 required).

### Pre-registration 2 (2026-12-08): the Phase 1 search configuration, end to end

Written before either arm runs. The held-out queries have been used once, in pre-registration 1 (video scope, aggregate metrics only; no per-query held-out output was inspected). Every Phase 1 setting below was chosen on dev (`eval/results/phase1/grid/`), with a partial replication on train queries.

- **Data:**
  - Every `qvh_val_heldout` query whose clip is indexed (the 134 of pre-registration 1).
  - Scope `corpus`. Each query searches one library of about 480 videos: the held-out 150 and dev 150 val clips that are indexed, the QVHighlights train clips, and the 9 human-set videos.
  - Every video in that library has `dense_frames` rows (backfilled 2026-12-08).
- **Arm A (Phase 0 configuration):** `heldout_prereg2_a.yaml`.
  - segment localiser;
  - cross-encoder rerank on;
  - no dense lane.
- **Arm B (Phase 1 configuration):** `heldout_prereg2_b.yaml`.
  - dense localiser in the top 10 videos (peak-span δ = 0.5, visual evidence only);
  - dense lane 0.8;
  - rerank off;
  - interleaved per-video ordering.
- **Analysis:** `scripts/heldout_prereg2.py`, paired by query id.
  - Primary: Δ R1@0.5 (B − A), end-to-end top-1 moment correctness.
  - Secondary: Δ mAP and Δ MRR.
  - Paired bootstrap, 10k resamples, with Holm over the three.
- **Success criterion:** Δ R1@0.5 > 0 with Holm-adjusted p < 0.05.
  - If it holds, the Phase 1 configuration is confirmed as the default.
  - If it fails, the defaults revert to the dense localiser alone (what pre-registration 1 established), and the dense lane, rerank removal and interleaving are reported as dev-only.
  - A Holm-significant MRR decrease is reported as a cost, whatever the primary result.
- **Expectations from dev** (stated so the result can be read against them):
  - dev corpus R1@0.5 0.099 → 0.356, mAP 0.024 → 0.198, MRR 0.553 → 0.550;
  - train corpus replication R1@0.5 0.065 → 0.333.
- **Descriptive only:**
  - R1@0.7, hit@1, hit@10;
  - latency p50/p95, measured with the indexing workers stopped;
  - the video@k decomposition (`scripts/phase1_bottlenecks.py`).
- **One run per arm.** The results are committed whatever they are.
- **Deviations (logged as they happen):** none.

## Held-out unsealing log

| date | spec(s) | pre-registered comparison | result file |
|---|---|---|---|
| 2026-12-08 | `qvh_val_heldout` (system default) vs `phase1_dense_siglip.py --subset heldout` | Pre-registration 1. **Success.** n=134 paired (130 of 150 clips available). Δ mAP +0.241 [+0.187, +0.295] (0.047 → 0.288); Δ R1@0.5 +0.321 (0.187 → 0.507); Δ R1@0.7 +0.284 (0.045 → 0.328); all Holm p < 0.0001. Dev → held-out for B: mAP 0.352 → 0.288. | `eval/results/heldout/prereg1_result.json` |
| 2026-12-08 | `heldout_prereg2_a` vs `heldout_prereg2_b` (corpus scope, ~480 videos) | Pre-registration 2. **Success.** n=134 paired. Δ R1@0.5 +0.216 [+0.142, +0.291] (0.067 → 0.284); Δ mAP +0.151 [+0.107, +0.199] (0.021 → 0.172); both Holm p < 0.0001. Δ MRR +0.042 [−0.005, +0.088], p_holm 0.079 (no cost). Descriptive: latency p50 380 → 194 ms, p95 762 → 302 ms; video@1 0.448 → 0.515; R1@0.5 given the right top video 0.150 → 0.551; hit@10 0.784 → 0.739. Dev → held-out for B: R1@0.5 0.356 → 0.284. | `eval/results/heldout/prereg2_result.json` |
