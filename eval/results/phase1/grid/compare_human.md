! human_dense vs human_plus_dense_lane: code differs: dc7fe4b -> 4952619 (treated as the treatment)
! human_dense vs human_plus_dense_lane_no_rerank: code differs: dc7fe4b -> 4952619 (treated as the treatment)
! human_dense vs human_exhaustive_dense_only: code differs: dc7fe4b -> 4952619 (treated as the treatment)

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| human_dense | 0.469 | 0.220 | 0.122 | 0.317 | 0.249 | 0.142 | 0.390 | 0.585 | 0.585 | 0.499 | 368 |
| human_plus_dense_lane | 0.492 | 0.244 | 0.122 | 0.317 | 0.268 | 0.146 | 0.415 | 0.585 | 0.610 | 0.521 | 364 |
| human_plus_dense_lane_no_rerank | 0.492 | 0.244 | 0.122 | 0.317 | 0.268 | 0.146 | 0.415 | 0.585 | 0.610 | 0.521 | 110 |
| human_exhaustive_dense_only | 0.495 | 0.244 | 0.098 | 0.317 | 0.268 | 0.135 | 0.415 | 0.585 | 0.634 | 0.529 | 87 |
| human | 0.506 | 0.024 | 0.024 | 0.024 | 0.024 | 0.019 | 0.415 | 0.634 | 0.658 | 0.543 | 301 |

Paired bootstrap vs human_dense (10k resamples; Holm-Bonferroni over all 16 deltas below, * = adjusted p < 0.05):
  human_plus_dense_lane  Δmrr +0.022  [95% CI +0.000, +0.063]  p=0.2510 p_holm=1.0000  n=41
  human_plus_dense_lane  Δrecall@5 +0.000  [95% CI +0.000, +0.000]  p=1.0000 p_holm=1.0000  n=41
  human_plus_dense_lane  Δr1@0.5 +0.024  [95% CI +0.000, +0.073]  p=0.7196 p_holm=1.0000  n=41
  human_plus_dense_lane  Δmap +0.004  [95% CI +0.000, +0.011]  p=0.7196 p_holm=1.0000  n=41
  human_plus_dense_lane_no_rerank  Δmrr +0.022  [95% CI +0.000, +0.063]  p=0.2510 p_holm=1.0000  n=41
  human_plus_dense_lane_no_rerank  Δrecall@5 +0.000  [95% CI +0.000, +0.000]  p=1.0000 p_holm=1.0000  n=41
  human_plus_dense_lane_no_rerank  Δr1@0.5 +0.024  [95% CI +0.000, +0.073]  p=0.7196 p_holm=1.0000  n=41
  human_plus_dense_lane_no_rerank  Δmap +0.004  [95% CI +0.000, +0.011]  p=0.7196 p_holm=1.0000  n=41
  human_exhaustive_dense_only  Δmrr +0.025  [95% CI -0.034, +0.093]  p=0.4030 p_holm=1.0000  n=41
  human_exhaustive_dense_only  Δrecall@5 +0.000  [95% CI +0.000, +0.000]  p=1.0000 p_holm=1.0000  n=41
  human_exhaustive_dense_only  Δr1@0.5 +0.024  [95% CI -0.049, +0.122]  p=0.7820 p_holm=1.0000  n=41
  human_exhaustive_dense_only  Δmap -0.007  [95% CI -0.051, +0.026]  p=0.8998 p_holm=1.0000  n=41
                 human  Δmrr +0.036  [95% CI -0.085, +0.160]  p=0.5898 p_holm=1.0000  n=41
                 human  Δrecall@5 +0.049  [95% CI -0.073, +0.195]  p=0.6102 p_holm=1.0000  n=41
                 human  Δr1@0.5 -0.195  [95% CI -0.317, -0.073]  p=0.0004 p_holm=0.0060  n=41 *
                 human  Δmap -0.123  [95% CI -0.212, -0.048]  p=0.0000 p_holm=0.0000  n=41 *

Per-group deltas below are exploratory: unadjusted 95% CIs, no significance claimed.

### multi

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| human_dense | 0.571 | 0.429 | 0.286 | 0.429 | 0.429 | 0.286 | 0.571 | 0.571 | 0.571 | 0.571 | 457 |
| human_plus_dense_lane | 0.571 | 0.429 | 0.286 | 0.429 | 0.429 | 0.286 | 0.571 | 0.571 | 0.571 | 0.571 | 364 |
| human_plus_dense_lane_no_rerank | 0.571 | 0.429 | 0.286 | 0.429 | 0.429 | 0.286 | 0.571 | 0.571 | 0.571 | 0.571 | 110 |
| human_exhaustive_dense_only | 0.571 | 0.429 | 0.286 | 0.429 | 0.429 | 0.286 | 0.571 | 0.571 | 0.571 | 0.571 | 87 |
| human | 0.691 | 0.143 | 0.143 | 0.143 | 0.143 | 0.114 | 0.571 | 0.857 | 0.857 | 0.733 | 298 |
  human_plus_dense_lane  Δmrr +0.000  [95% CI +0.000, +0.000]  n=7
  human_plus_dense_lane_no_rerank  Δmrr +0.000  [95% CI +0.000, +0.000]  n=7
  human_exhaustive_dense_only  Δmrr +0.000  [95% CI +0.000, +0.000]  n=7
                 human  Δmrr +0.119  [95% CI -0.167, +0.452]  n=7

### ocr

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| human_dense | 0.750 | 0.500 | 0.333 | 0.500 | 0.500 | 0.317 | 0.667 | 0.833 | 0.833 | 0.772 | 340 |
| human_plus_dense_lane | 0.750 | 0.500 | 0.333 | 0.500 | 0.500 | 0.317 | 0.667 | 0.833 | 0.833 | 0.772 | 381 |
| human_plus_dense_lane_no_rerank | 0.750 | 0.500 | 0.333 | 0.500 | 0.500 | 0.317 | 0.667 | 0.833 | 0.833 | 0.772 | 114 |
| human_exhaustive_dense_only | 0.625 | 0.333 | 0.167 | 0.500 | 0.375 | 0.192 | 0.500 | 0.833 | 0.833 | 0.677 | 85 |
| human | 0.833 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.833 | 0.833 | 0.833 | 0.833 | 313 |
  human_plus_dense_lane  Δmrr +0.000  [95% CI +0.000, +0.000]  n=6
  human_plus_dense_lane_no_rerank  Δmrr +0.000  [95% CI +0.000, +0.000]  n=6
  human_exhaustive_dense_only  Δmrr -0.125  [95% CI -0.375, +0.000]  n=6
                 human  Δmrr +0.083  [95% CI +0.000, +0.250]  n=6

### speech

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| human_dense | 0.300 | 0.100 | 0.100 | 0.100 | 0.114 | 0.104 | 0.300 | 0.300 | 0.300 | 0.300 | 496 |
| human_plus_dense_lane | 0.300 | 0.100 | 0.100 | 0.100 | 0.114 | 0.104 | 0.300 | 0.300 | 0.300 | 0.300 | 491 |
| human_plus_dense_lane_no_rerank | 0.300 | 0.100 | 0.100 | 0.100 | 0.114 | 0.104 | 0.300 | 0.300 | 0.300 | 0.300 | 118 |
| human_exhaustive_dense_only | 0.300 | 0.100 | 0.100 | 0.100 | 0.114 | 0.104 | 0.300 | 0.300 | 0.300 | 0.300 | 107 |
| human | 0.500 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.400 | 0.600 | 0.600 | 0.526 | 407 |
  human_plus_dense_lane  Δmrr +0.000  [95% CI +0.000, +0.000]  n=10
  human_plus_dense_lane_no_rerank  Δmrr +0.000  [95% CI +0.000, +0.000]  n=10
  human_exhaustive_dense_only  Δmrr +0.000  [95% CI +0.000, +0.000]  n=10
                 human  Δmrr +0.200  [95% CI -0.050, +0.500]  n=10

### visual

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| human_dense | 0.431 | 0.111 | 0.000 | 0.333 | 0.171 | 0.050 | 0.278 | 0.667 | 0.667 | 0.490 | 367 |
| human_plus_dense_lane | 0.481 | 0.167 | 0.000 | 0.333 | 0.213 | 0.058 | 0.333 | 0.667 | 0.722 | 0.541 | 300 |
| human_plus_dense_lane_no_rerank | 0.481 | 0.167 | 0.000 | 0.333 | 0.213 | 0.058 | 0.333 | 0.667 | 0.722 | 0.541 | 94 |
| human_exhaustive_dense_only | 0.529 | 0.222 | 0.000 | 0.333 | 0.255 | 0.074 | 0.389 | 0.667 | 0.778 | 0.590 | 57 |
| human | 0.328 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.222 | 0.500 | 0.556 | 0.382 | 261 |
  human_plus_dense_lane  Δmrr +0.051  [95% CI +0.000, +0.144]  n=18
  human_plus_dense_lane_no_rerank  Δmrr +0.051  [95% CI +0.000, +0.144]  n=18
  human_exhaustive_dense_only  Δmrr +0.099  [95% CI +0.009, +0.218]  n=18
                 human  Δmrr -0.103  [95% CI -0.276, +0.062]  n=18

Per-query MRR changes vs human_dense:
  human_plus_dense_lane [human.bigbuckbunny.1] 0.25 -> 1.00  River
  human_plus_dense_lane [human.bigbuckbunny.10] 0.00 -> 0.17  Bird gets hit in head by acord
  human_plus_dense_lane_no_rerank [human.bigbuckbunny.1] 0.25 -> 1.00  River
  human_plus_dense_lane_no_rerank [human.bigbuckbunny.10] 0.00 -> 0.17  Bird gets hit in head by acord
  human_exhaustive_dense_only [human.bigbuckbunny.1] 0.25 -> 1.00  River
  human_exhaustive_dense_only [human.bigbuckbunny.10] 0.00 -> 0.11  Bird gets hit in head by acord
  human_exhaustive_dense_only [human.bigbuckbunny.2] 0.25 -> 1.00  Bird Chirping
  human_exhaustive_dense_only [human.bigbuckbunny.8] 0.00 -> 0.17  Big Bucky Bunny gets hit with acorns
  human_exhaustive_dense_only [human.mit_streams.4] 1.00 -> 0.25  Iterative factorial method
             human [human.bigbuckbunny.1] 0.25 -> 0.50  River
             human [human.bigbuckbunny.5] 0.50 -> 1.00  Big Buck Bunny smells flowers
             human [human.bigbuckbunny.7] 1.00 -> 0.00  Big Buck Bunny chases butterfly
             human [human.bigbuckbunny.9] 1.00 -> 0.50  Big Buck Bunny shoots bow and arrow
             human [human.mit_amortized.1] 1.00 -> 0.50  Amortized Analysis Explained
             human [human.mit_amortized.3] 0.00 -> 0.33  Recap of Amortized Algorithms
             human [human.mit_asymptotic.2] 0.00 -> 0.50  Professor answers questions about substitution method
             human [human.mit_imagenet_cnn.1] 0.00 -> 1.00  progress of deep learning is based on neural network competi
             human [human.mit_imagenet_cnn.2] 0.00 -> 1.00  Overfitting reduction
             human [human.mit_redblack.2] 0.00 -> 1.00  RBT Insert algorithm
             human [human.mit_redblack.3] 0.50 -> 1.00  BST rotation procedure
             human [human.mit_streams.6] 1.00 -> 0.50  Professor explains functional programming with example of ra
             human [human.spring.2] 0.25 -> 0.11  Dog fetches tree branch
             human [human.spring.4] 0.50 -> 1.00  Dog and girl walk down mountain
             human [human.spring.5] 1.00 -> 0.33  Dog and girl walk through spooky forest
             human [human.tool_grab_only.1] 0.50 -> 0.00  Robot unscrews
             human [human.tool_grab_only.2] 0.50 -> 0.20  Robot opens door
