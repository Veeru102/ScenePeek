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

## Held-out unsealing log

| date | spec(s) | pre-registered comparison | result file |
|---|---|---|---|
| — | — | — | — |
