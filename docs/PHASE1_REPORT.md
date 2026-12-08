# Phase 1: precise localisation and end-to-end retrieval (2026-12-08)

This report follows [`PHASE0_REPORT.md`](PHASE0_REPORT.md) and uses the same tags:
- **[measured]:** a number produced in this phase, with the artifact named.
- **[verified]:** reproduced by a test or by reading the code.
- **[hypothesis]:** not tested.

Paid compute: $0. Everything ran on one M3 Pro: Postgres and SeaweedFS in Docker, models on MPS.

## 1. Verdict

- **Per-second SigLIP localisation generalises, and it is now the search pipeline's default.** It passed two pre-registered held-out comparisons, each run once, with the analysis committed beforehand.

  | held-out QVHighlights, n = 134 | Phase 0 | Phase 1 | Δ [95 % CI], Holm p |
  |---|---|---|---|
  | **Pre-registration 1**, within one video: mAP | 0.047 | **0.288** | +0.241 [+0.187, +0.295], < 1e-4 |
  | R1@0.5 / R1@0.7 | 0.187 / 0.045 | 0.507 / 0.328 | both < 1e-4 |
  | **Pre-registration 2**, a 479-video library, end to end: R1@0.5 | 0.067 | **0.284** | +0.216 [+0.142, +0.291], < 1e-4 |
  | mAP | 0.021 | 0.172 | +0.151 [+0.107, +0.199], < 1e-4 |
  | MRR (±3 s overlap) | 0.514 | 0.556 | +0.042 [−0.005, +0.088], 0.079 (no cost) |
  | latency p50 / p95 (descriptive) | 380 / 762 ms | **194 / 302 ms** | |

  - **Before vs after:** before Phase 1, a correct top-1 moment within IoU ≥ 0.5 came back for 7 % of held-out queries over a 479-video library. It now comes back for 28 %, in half the time.
  - **The old ceiling:** Phase 1 also beats the best possible ordering of Phase 0's own segments. The segment oracle scores mAP 0.089 on held-out data and Phase 1 scores 0.288 [measured].
- **The simplest architecture won.**
  - An exact scan over every second of every video costs 17.5 ms at 27 hours of video. It is better than selective refinement and needs no index (§4).
  - Hierarchical indexing, ANN infrastructure and the cross-encoder reranker all lost a measured comparison or had no measured benefit, so none of them ships.
- **Combining multimodal evidence did not improve localisation in any form tried (§5).** Every fixed mix of frame, transcript and reranker curves lost mAP on QVH train, and a parameter-free per-video evidence selector traded wins on speech queries for losses on visual ones. This is the main open problem.
- **The loss now splits about evenly between finding the right video and localising within it.** On held-out data the right video is ranked first for 52 % of queries, and given that, the top span is correct for 55 % (§6).

## 2. What changed in the product

| commit | change | evidence |
|---|---|---|
| 2293398 | A video's worker scratch is deleted once it is finalised (`keep_media_cache` to keep it). | 16 GiB free could not hold scratch for 400 clips (~25 MB each) [measured]. |
| 5177334 | **Dense frame index.** `dense_frames` table (migration 0009): 1 fps SigLIP image embeddings, halfvec(768), written in the same fenced transaction as the chunk's segments. `reindex-dense` backfills existing videos idempotently. | `tests/test_localize.py` (write idempotency, timestamp boundary) [verified] |
| 5177334 | **Dense localiser** (`search/localize.py`): smooth σ = 1 s, grow a span around each local maximum while the curve ≥ peak − δ(peak − median), rank by inside − outside contrast, NMS. Search re-localises within the top 10 videos. Videos without dense rows fall back to segment hits. | Matches the held-out script over 200 random curves × 3 δ [verified]. Integrated dev mAP 0.355 vs script 0.352 [measured]. |
| d2bb779 | **Dense lane:** nearest seconds over all of `dense_frames`, mapped to their segments, fused with the other lanes. | §4 |
| d2bb779, a9a6592 | **Corpus-scope evaluation** over a declared union of datasets (`corpus:` in a spec). Sealed held-out clips cannot enter a non-held-out run even as distractors. Per-stage timings are stored in every report row. `scripts/phase1_bottlenecks.py` adds the video@k decomposition. | `tests/test_experiment.py` [verified] |
| 21de05c | Defaults: `localizer=dense`, `dense_frames_enabled=true` | Pre-registration 1 |
| 2905530 | Defaults: dense lane 0.8, **cross-encoder rerank off**. The fallback path obeys `max_hits_per_video`. | §4 and Pre-registration 2 |
| a981d01 | Default `localize_order=interleave`: each video's best span first, then the second-best, and so on. | §4 |
| b149d7b, 7f0dae5 | Options kept at their off settings: `localize_evidence` (transcript and reranker curves), `localize_gate=sharpest`, `localize_mix` (normalised). | §5. Each lost on train, so the defaults are unchanged. |
| cd66102, 40faa4d | Pre-registration 2 and its result | `eval/PROTOCOL.md` |

Settings that did not change: the segment index, all other lanes, ASR, OCR, models and the job system. Nothing was trained.

## 3. Data used in Phase 1

| set | role | clips indexed | queries | used for |
|---|---|---|---|---|
| QVH val dev 150 | dev | 130 (20 offline) | 132 | choosing every setting |
| QVH train 250 | train | 210 (40 offline) | 216 | fitting evidence weights; replicating dev choices |
| QVH val held-out 150 | **sealed** | 130 | 134 | two pre-registered runs only |
| human set | dev | 9 videos | 41 | real intent, speech and OCR queries |

Every one of the 479 videos has dense rows: 96,615 seconds, about 26.8 h of video. Clips are unavailable when YouTube removed them or they are age- or member-restricted. All offline clips are excluded from both arms of every comparison.

## 4. End-to-end retrieval: selective vs exhaustive [measured, dev corpus unless stated]

Dev queries search a 349-video library: the dev clips, the train clips and the human-set videos. n = 132. Results in `eval/results/phase1/grid/`, paired tests in `grid/compare_*.md`.

| configuration | video@1 | video@10 | R1@0.5 given the right top-1 video | R1@0.5 | mAP | MRR | p50 ms |
|---|---|---|---|---|---|---|---|
| Phase 0 (segment spans, rerank) | 0.470 | 0.788 | 0.210 | 0.099 | 0.024 | 0.553 | 314 |
| dense localiser in the top **1** video | 0.470 | 0.470 | 0.629 | 0.295 | 0.177 | 0.424 | 331 |
| … in the top **3** / **10** / **30** videos | 0.470 | 0.712 | 0.629 | 0.295 | 0.193 | 0.475 | 337 / 364 / 415 |
| top 10 + dense lane | 0.538 | 0.712 | 0.662 | 0.356 | 0.222 | 0.537 | 393 |
| … rerank off | 0.515 | 0.705 | 0.691 | 0.356 | 0.222 | 0.520 | 183 |
| **… interleaved (Phase 1 default)** | 0.515 | **0.818** | 0.691 | 0.356 | 0.198 | 0.550 | **174** |
| exhaustive dense lane only, no other lanes | 0.553 | 0.712 | 0.658 | 0.364 | 0.234 | 0.547 | 154 |
| keyframe SigLIP lane only | 0.515 | 0.705 | 0.662 | 0.341 | 0.216 | 0.517 | 109 |
| transcript lanes only | 0.174 | 0.242 | 0.522 | 0.091 | 0.047 | 0.152 | 86 |

- **Selective refinement saturates at 3 videos.**
  - Refining 3, 10 or 30 videos gives identical top-1 metrics. The only gains past 3 are on the lower ranks.
  - Cost grows with the number of videos, mostly from fetching the curves: 22 ms to localise 10 videos.
- **Exhaustive per-second retrieval helps.**
  - Adding the dense lane to the fused system: R1@0.5 +0.061, mAP +0.029, MRR +0.062, all Holm-significant.
  - It replicates on train queries over the same library: R1@0.5 +0.042, mAP +0.024, p_holm 0.08 and 0.051.
  - On QVHighlights, the dense lane alone matches or beats the full system, but QVH queries are visual. On the human set it loses on OCR queries (MRR 0.75 → 0.63). That is why it ships as a lane, not a replacement.
- **Unexplained:** replacing the keyframe lane with the dense lane, rather than adding it, collapses video@1 to 0.303. I have not traced why. I suspect the heuristic router weights `visual` and `dense` together, and that interacts with fusion normalisation [hypothesis]. The shipped configuration keeps both lanes.
- **The cross-encoder reranker no longer earns its cost.**
  - With dense localisation it changes no span: R1 and mAP are identical with and without it.
  - It moves MRR −0.017 (n.s.) for about 210 ms of a 390 ms query.
  - It was the single most expensive stage. Removing it halves latency, which Pre-registration 2 confirmed on held-out data: p50 380 → 194 ms.
- **Interleaving fixes a recall problem the dense path introduced.**
  - Three spans per video, grouped by video, filled the first page with 4 distinct videos instead of 8.
  - Interleaving raises video@10 from 0.705 to 0.818 (train: 0.731 → 0.838) and MRR by 0.03–0.04, both Holm-significant on train.
  - It costs mAP −0.02, because the right video's 2nd and 3rd spans rank lower. Top-1 is unchanged.
  - With top-1 video accuracy around 0.5, coverage is worth more. Single-video search is unaffected.

**Cost of exhaustive scoring** (`scripts/phase1_dense_ann.py`, `eval/results/phase1/dense_ann.json`):

| | value |
|---|---|
| storage | 2.1 kB per second of video: **7.6 MB per hour**. All 26.8 h take 196 MB. |
| indexing | **66 s of MPS per hour of video**, about 1.8 % of realtime including fetch and decode. That is about a sixth of ASR's cost (~410 s/h). |
| exact top-600 scan over all 96.6k seconds | **17.5 ms p50** (19.4 ms p95), no index |
| HNSW (m = 16, ef_construction = 64, ef_search = 600) | build 16.5 s, +188 MB (as large as the table), 7.0 ms p50, **recall@600 0.90** |

An exact scan is the right default at this scale. Its cost grows linearly, about 0.18 µs per stored second, so an index pays for itself at roughly 1M seconds (about 280 h of video) [hypothesis]. At that point ~10 % recall loss enters a lane that is currently exact, and the end-to-end effect of that loss has not been measured. A filtered scan (`video_id = ANY(...)`, a quarter to half of the library) was *slower* than the full scan, 24–33 ms: the array filter costs more than the rows it skips.

## 5. Combining multimodal evidence for localisation [measured, QVH train video scope, n = 216]

Within each video, the per-second visual curve was combined with:
- a transcript curve: each segment's text-embedding similarity, painted over its seconds;
- a reranker curve: cross-encoder scores, painted the same way.

The curves are z-scored and mixed. The weights were fitted on train, never dev.

| evidence | R1@0.5 | R1@0.7 | mAP |
|---|---|---|---|
| **frames only (default)** | **0.542** | **0.394** | **0.337** |
| + transcript ×0.25 / ×0.5 / ×1.0 | 0.514 / 0.514 / 0.407 | 0.380 / 0.356 / 0.236 | 0.330 / 0.296 / 0.235 |
| + reranker ×0.5 | 0.375 | 0.236 | 0.259 |
| + transcript ×0.5 + reranker ×0.5 | 0.366 | 0.222 | 0.234 |
| per-video evidence selection (`gate=sharpest`) | 0.477 | 0.329 | 0.270 |
| segment spans (Phase 0) | 0.130 | 0.051 | 0.036 |

- **Every fixed mix loses, and adding more transcript loses more.**
  - QVHighlights clips are vlogs whose speech rarely describes the moment in the query.
  - The transcript and reranker signals are also segment-level, about 10 s wide, so painting them per second blurs the peak.
- **The evidence selector shows the tradeoff clearly.**
  - Per video, it keeps whichever curve has the most prominent peak.
  - On the human set (with rerank on) it raises speech-query MRR from 0.30 to 0.56 and overall MRR from 0.47 to 0.53.
  - It costs 0.07 mAP on QVH train, so it is off.
- **Dense peak contrast as a video-ranking signal** (`localize_mix`, train corpus): video@1 falls from 0.509 to 0.398 at mix 1.0, while R1@0.5 given the right video *rises* to 0.744. A sharp peak means a video is easy to localise, not that it is relevant. The first sweep of this option was a no-op because of a scale bug. It was fixed in 7f0dae5, and the superseded runs are kept in `grid/superseded_mix_raw_scale/`.

**Human set at the final defaults** (dev, n = 41, `eval/results/phase1/human_phase1_default.json`, compared with Phase 0):
- R1@0.5 0.024 → **0.244** (Holm 0.001);
- mAP 0.019 → **0.152** (Holm < 1e-4);
- MRR 0.506 → 0.476 (n.s.);
- latency p50 301 → **100 ms**.

| query type | n | MRR, Phase 0 → Phase 1 (exploratory) |
|---|---|---|
| visual | 18 | 0.33 → **0.46** |
| speech | 10 | 0.50 → **0.30** |
| OCR | 6 | 0.83 → 0.71 |
| multi | 7 | 0.69 → 0.57 |

For speech and OCR queries, the visual localiser moves the span off the moment where the words are said or shown.

## 6. Remaining bottlenecks (in order of measured cost)

1. **Finding the right video.**
   - Held-out, 479 videos: video@1 is 0.515 and video@10 is 0.828.
   - QVHighlights labels one video per query, and many queries are generic ("a woman talks to the camera"), so some "misses" are unlabelled correct answers. That fraction has not been measured.
2. **Localising within the right video.**
   - Held-out: R1@0.5 given the right top video is 0.551.
   - End-to-end R1@0.5 (0.284) ≈ 0.515 × 0.551. The two halves cost about the same.
   - Both rest on zero-shot cosine similarity plus heuristics, and §5 shows that hand-built signals derived from the curve do not transfer.
3. **Speech and OCR moments.**
   - The localiser is visual-only. The obvious multimodal combinations lose on QVH and win on the human set.
   - No dataset in the repo can fit that choice. QVH has no speech-grounded queries, and the human set (n = 41) is dev.
4. **Evaluation capacity.**
   - The QVH held-out set has been used twice, both times as pre-registered single runs. A third look should use a freshly drawn set: about 1,200 val clips remain untouched.
   - Claims about speech and OCR need a held-out human set written blind. Re-partitioning the current one would not make it held-out.
5. **Latency.**
   - p50 is now 194 ms: candidate lanes 118 ms, query encoding 24, localisation 20, fusion 4.
   - The dense lane adds 10–60 ms to candidates, depending on the run. Its scan cost grows linearly with the library.
6. **Hit@10 dropped slightly on held-out:** 0.784 → 0.739 (descriptive). The localiser only searches the top 10 videos, and three spans per video crowd the list after interleaving.

## 7. Recommendation: the highest-leverage next contribution

**A small learned scorer over the per-second evidence, trained on QVHighlights train.** It would replace both hand-built heuristics: the peak-span rule within a video, and the min-max score fusion across videos.

**Why this, and why now:**
- **It addresses both bottlenecks at once.**
  - Both bottlenecks (§6.1, §6.2) cost about the same and rest on heuristics.
  - The failures in §5 are the typical sign of a combination problem that needs learning from data: fixed mixing weights lose, the parameter-free selector trades one query type for another, and curve sharpness anticorrelates with relevance.
- **The inputs already exist for every indexed video, at no extra cost:**
  - the dense visual curve;
  - the transcript, OCR and lane curves;
  - the segment-lane scores.
- **The model is small.** A 1-D temporal convolution or a two-layer transformer over about 150 time steps, with roughly 10⁵ parameters. It outputs span boundaries and a per-video relevance score. It trains on the CPU in minutes, adds no large model, and serving cost stays at about one forward pass per candidate video.
- **The training data is published.** QVH train has about 7k queries with temporal labels. Only 210 clips are indexed now, so this needs approval to fetch roughly 2–3k more train clips.
  - Dense-only indexing: about 2.5 h of MPS.
  - Download: transient, deleted after indexing.
  - Storage: about 1 GB of `dense_frames`.
  - Cost: $0.
- **It has a clean test:**
  - Pre-registration 3 on a freshly drawn held-out set;
  - primary metric R1@0.5 at corpus scope vs the Phase 1 default.
- **It gives speech and OCR evidence a principled way in.** The model learns when each curve is informative instead of following a hand-set rule. That only shows up on speech-heavy queries, though, so it needs the blind human held-out set (§6.4) to be measured.

**What not to do next:**
- **ANN or hierarchical indexing:** an exact scan takes 17.5 ms, and an index only pays off around 280 h of video.
- **Bigger embedding models:** the gap is in how evidence is combined, not in its quality. Frames alone already find the right video half the time.
- **Fine-tuning the cross-encoder:** it no longer affects which spans are returned.

## 8. Reproducing

```sh
# held-out pre-registrations (already run; results committed)
scenepeek eval run -c eval/experiments/heldout_prereg2_{a,b}.yaml --unseal-heldout
backend/.venv/bin/python scripts/heldout_prereg2.py eval/results/heldout/prereg2_{a,b}.json
# dev / train grid
scenepeek eval run -c eval/experiments/phase1/<spec>.yaml
backend/.venv/bin/python scripts/phase1_bottlenecks.py <spec>.yaml <report>.json ...
backend/.venv/bin/python scripts/phase1_dense_ann.py
```

Database backups from before and after Phase 0 are in `~/ScenePeek-backups/`, outside the repo, with SHA256SUMS. Stale model caches are kept, as instructed.

## 9. Commits

```
2293398 Drop a video's worker scratch once it is finalized
9906751 Pre-register held-out comparison 1: dense peak-span vs the system
5177334 Dense per-second localisation stage (off by default)
d2bb779 Corpus-scope evaluation over a declared corpus; exhaustive dense lane
a9a6592 Phase 1 specs, per-stage timings in reports, bottleneck decomposition
e072b87 Log pre-registration 1 deviations: Docker crash/restart; dev integration parity passed
dc7fe4b Held-out pre-registration 1: dense peak-span localisation generalises
21de05c Make dense localisation the default (pre-registration 1 passed)
c716125 Phase 1 experiment grid: localisation evidence (train) and corpus-scope retrieval (dev)
4952619 Phase 1 grid: human-set and no-rerank variants
b149d7b Evidence selection for localisation: localize_gate=sharpest
0a321d8 Phase 1 grid: evidence-gate variants
2fbb2f6 Phase 1: confirmation specs on train queries at corpus scope
2905530 Search defaults: dense lane on, cross-encoder rerank off; localize_order option
08a87fe Phase 1 grid: interleave variants
a981d01 localize_order=interleave by default
cd66102 Pre-registration 2: Phase 1 search configuration vs Phase 0, held-out, corpus scope
40faa4d Pre-registration 2 result: success; Phase 1 grid, train confirmation and dense-scan cost
3c50d49 Phase 1 grid: localize_mix (dense contrast in cross-video ranking), fit on train corpus
7f0dae5 localize_mix: normalise best-span contrast across videos before mixing
```
