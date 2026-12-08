! human vs human__bm25: effective settings differ: {'llm_enabled': False, 'plan_sources': ['heuristic']} vs {'baseline': 'bm25'}
! human vs human__oracle_segment: effective settings differ: {'llm_enabled': False, 'plan_sources': ['heuristic']} vs {'baseline': 'oracle_segment'}
! human vs human__random: effective settings differ: {'llm_enabled': False, 'plan_sources': ['heuristic']} vs {'baseline': 'random'}

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| human | 0.506 | 0.024 | 0.024 | 0.024 | 0.024 | 0.019 | 0.415 | 0.634 | 0.658 | 0.543 | 277 |
| human_siglip_only | 0.429 | 0.024 | 0.024 | 0.024 | 0.024 | 0.019 | 0.366 | 0.537 | 0.561 | 0.461 | 56 |
| human_no_visual | 0.323 | 0.000 | 0.000 | 0.024 | 0.006 | 0.005 | 0.268 | 0.390 | 0.390 | 0.340 | 255 |
| human_no_rerank | 0.492 | 0.024 | 0.024 | 0.024 | 0.024 | 0.019 | 0.390 | 0.634 | 0.658 | 0.533 | 73 |
| human_text_only | 0.305 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.268 | 0.342 | 0.342 | 0.315 | 39 |
| human__bm25 | 0.369 | 0.024 | 0.000 | 0.049 | 0.033 | 0.011 | 0.342 | 0.415 | 0.463 | 0.391 | 0.000 |
| human__oracle_segment | 1.000 | 0.146 | 0.024 | 0.146 | 0.146 | 0.044 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| human__random | 0.006 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.002 | 0.010 | 0.022 | 0.010 | 0.000 |

Paired bootstrap vs human (10k resamples; Holm-Bonferroni over all 28 deltas below, * = adjusted p < 0.05):
     human_siglip_only  Δmrr -0.077  [95% CI -0.197, +0.039]  p=0.2044 p_holm=1.0000  n=41
     human_siglip_only  Δrecall@5 -0.098  [95% CI -0.244, +0.024]  p=0.1988 p_holm=1.0000  n=41
     human_siglip_only  Δr1@0.5 +0.000  [95% CI +0.000, +0.000]  p=1.0000 p_holm=1.0000  n=41
     human_siglip_only  Δmap +0.000  [95% CI +0.000, +0.000]  p=1.0000 p_holm=1.0000  n=41
       human_no_visual  Δmrr -0.182  [95% CI -0.299, -0.075]  p=0.0004 p_holm=0.0084  n=41 *
       human_no_visual  Δrecall@5 -0.244  [95% CI -0.390, -0.122]  p=0.0002 p_holm=0.0044  n=41 *
       human_no_visual  Δr1@0.5 -0.024  [95% CI -0.073, +0.000]  p=0.7234 p_holm=1.0000  n=41
       human_no_visual  Δmap -0.015  [95% CI -0.044, +0.000]  p=0.7234 p_holm=1.0000  n=41
       human_no_rerank  Δmrr -0.013  [95% CI -0.066, +0.039]  p=0.5994 p_holm=1.0000  n=41
       human_no_rerank  Δrecall@5 +0.000  [95% CI -0.073, +0.073]  p=1.0000 p_holm=1.0000  n=41
       human_no_rerank  Δr1@0.5 +0.000  [95% CI +0.000, +0.000]  p=1.0000 p_holm=1.0000  n=41
       human_no_rerank  Δmap +0.000  [95% CI +0.000, +0.000]  p=1.0000 p_holm=1.0000  n=41
       human_text_only  Δmrr -0.201  [95% CI -0.323, -0.088]  p=0.0000 p_holm=0.0000  n=41 *
       human_text_only  Δrecall@5 -0.293  [95% CI -0.439, -0.146]  p=0.0000 p_holm=0.0000  n=41 *
       human_text_only  Δr1@0.5 -0.024  [95% CI -0.073, +0.000]  p=0.7234 p_holm=1.0000  n=41
       human_text_only  Δmap -0.020  [95% CI -0.059, +0.000]  p=0.7234 p_holm=1.0000  n=41
           human__bm25  Δmrr -0.137  [95% CI -0.270, -0.010]  p=0.0356 p_holm=0.6052  n=41
           human__bm25  Δrecall@5 -0.220  [95% CI -0.390, -0.073]  p=0.0096 p_holm=0.1920  n=41
           human__bm25  Δr1@0.5 +0.000  [95% CI -0.073, +0.073]  p=1.0000 p_holm=1.0000  n=41
           human__bm25  Δmap -0.008  [95% CI -0.039, +0.015]  p=0.7808 p_holm=1.0000  n=41
  human__oracle_segment  Δmrr +0.494  [95% CI +0.359, +0.629]  p=0.0000 p_holm=0.0000  n=41 *
  human__oracle_segment  Δrecall@5 +0.366  [95% CI +0.220, +0.512]  p=0.0000 p_holm=0.0000  n=41 *
  human__oracle_segment  Δr1@0.5 +0.122  [95% CI +0.024, +0.220]  p=0.0128 p_holm=0.2432  n=41
  human__oracle_segment  Δmap +0.024  [95% CI +0.005, +0.049]  p=0.0128 p_holm=0.2432  n=41
         human__random  Δmrr -0.499  [95% CI -0.635, -0.365]  p=0.0000 p_holm=0.0000  n=41 *
         human__random  Δrecall@5 -0.624  [95% CI -0.770, -0.477]  p=0.0000 p_holm=0.0000  n=41 *
         human__random  Δr1@0.5 -0.024  [95% CI -0.073, +0.000]  p=0.7234 p_holm=1.0000  n=41
         human__random  Δmap -0.019  [95% CI -0.059, +0.000]  p=0.7234 p_holm=1.0000  n=41

Per-group deltas below are exploratory: unadjusted 95% CIs, no significance claimed.

### multi

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| human | 0.691 | 0.143 | 0.143 | 0.143 | 0.143 | 0.114 | 0.571 | 0.857 | 0.857 | 0.733 | 277 |
| human_siglip_only | 0.607 | 0.143 | 0.143 | 0.143 | 0.143 | 0.114 | 0.571 | 0.714 | 0.714 | 0.633 | 63 |
| human_no_visual | 0.536 | 0.000 | 0.000 | 0.143 | 0.036 | 0.029 | 0.429 | 0.714 | 0.714 | 0.580 | 259 |
| human_no_rerank | 0.643 | 0.143 | 0.143 | 0.143 | 0.143 | 0.114 | 0.571 | 0.714 | 0.714 | 0.662 | 65 |
| human_text_only | 0.571 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.429 | 0.714 | 0.714 | 0.609 | 41 |
| human__bm25 | 0.643 | 0.000 | 0.000 | 0.143 | 0.048 | 0.038 | 0.571 | 0.714 | 0.857 | 0.694 | 0.000 |
| human__oracle_segment | 1.000 | 0.143 | 0.143 | 0.143 | 0.143 | 0.114 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| human__random | 0.014 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.007 | 0.018 | 0.040 | 0.020 | 0.000 |
     human_siglip_only  Δmrr -0.083  [95% CI -0.357, +0.167]  n=7
       human_no_visual  Δmrr -0.155  [95% CI -0.464, +0.190]  n=7
       human_no_rerank  Δmrr -0.048  [95% CI -0.143, +0.000]  n=7
       human_text_only  Δmrr -0.119  [95% CI -0.500, +0.214]  n=7
           human__bm25  Δmrr -0.048  [95% CI -0.286, +0.190]  n=7
  human__oracle_segment  Δmrr +0.310  [95% CI +0.071, +0.595]  n=7
         human__random  Δmrr -0.677  [95% CI -0.925, -0.368]  n=7

### ocr

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| human | 0.833 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.833 | 0.833 | 0.833 | 0.833 | 299 |
| human_siglip_only | 0.583 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.500 | 0.667 | 0.667 | 0.605 | 65 |
| human_no_visual | 0.750 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.667 | 0.833 | 0.833 | 0.772 | 241 |
| human_no_rerank | 0.750 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.667 | 0.833 | 0.833 | 0.772 | 63 |
| human_text_only | 0.667 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.667 | 0.667 | 0.667 | 0.667 | 54 |
| human__bm25 | 0.569 | 0.167 | 0.000 | 0.167 | 0.167 | 0.033 | 0.500 | 0.667 | 0.833 | 0.631 | 0.000 |
| human__oracle_segment | 1.000 | 0.167 | 0.000 | 0.167 | 0.167 | 0.033 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| human__random | 0.006 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.003 | 0.010 | 0.021 | 0.009 | 0.000 |
     human_siglip_only  Δmrr -0.250  [95% CI -0.583, +0.000]  n=6
       human_no_visual  Δmrr -0.083  [95% CI -0.250, +0.000]  n=6
       human_no_rerank  Δmrr -0.083  [95% CI -0.250, +0.000]  n=6
       human_text_only  Δmrr -0.167  [95% CI -0.500, +0.000]  n=6
           human__bm25  Δmrr -0.264  [95% CI -0.542, +0.000]  n=6
  human__oracle_segment  Δmrr +0.167  [95% CI +0.000, +0.500]  n=6
         human__random  Δmrr -0.828  [95% CI -0.997, -0.494]  n=6

### speech

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| human | 0.500 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.400 | 0.600 | 0.600 | 0.526 | 352 |
| human_siglip_only | 0.133 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.100 | 0.200 | 0.200 | 0.150 | 66 |
| human_no_visual | 0.500 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.400 | 0.600 | 0.600 | 0.526 | 281 |
| human_no_rerank | 0.467 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.300 | 0.700 | 0.700 | 0.526 | 86 |
| human_text_only | 0.450 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.400 | 0.500 | 0.500 | 0.463 | 39 |
| human__bm25 | 0.720 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.700 | 0.800 | 0.800 | 0.739 | 0.000 |
| human__oracle_segment | 1.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| human__random | 0.009 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.002 | 0.017 | 0.035 | 0.015 | 0.000 |
     human_siglip_only  Δmrr -0.367  [95% CI -0.617, -0.117]  n=10
       human_no_visual  Δmrr +0.000  [95% CI -0.150, +0.150]  n=10
       human_no_rerank  Δmrr -0.033  [95% CI -0.183, +0.117]  n=10
       human_text_only  Δmrr -0.050  [95% CI -0.150, +0.000]  n=10
           human__bm25  Δmrr +0.220  [95% CI +0.050, +0.450]  n=10
  human__oracle_segment  Δmrr +0.500  [95% CI +0.250, +0.800]  n=10
         human__random  Δmrr -0.491  [95% CI -0.744, -0.194]  n=10

### visual

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| human | 0.328 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.222 | 0.500 | 0.556 | 0.382 | 244 |
| human_siglip_only | 0.472 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.389 | 0.611 | 0.667 | 0.520 | 48 |
| human_no_visual | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 249 |
| human_no_rerank | 0.362 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.278 | 0.500 | 0.556 | 0.408 | 74 |
| human_text_only | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 41 |
| human__bm25 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| human__oracle_segment | 1.000 | 0.222 | 0.000 | 0.222 | 0.222 | 0.044 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| human__random | 0.003 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.001 | 0.004 | 0.007 | 0.004 | 0.000 |
     human_siglip_only  Δmrr +0.145  [95% CI +0.046, +0.260]  n=18
       human_no_visual  Δmrr -0.327  [95% CI -0.519, -0.154]  n=18
       human_no_rerank  Δmrr +0.034  [95% CI -0.004, +0.095]  n=18
       human_text_only  Δmrr -0.327  [95% CI -0.519, -0.154]  n=18
           human__bm25  Δmrr -0.327  [95% CI -0.519, -0.154]  n=18
  human__oracle_segment  Δmrr +0.673  [95% CI +0.481, +0.846]  n=18
         human__random  Δmrr -0.325  [95% CI -0.517, -0.152]  n=18

Per-query MRR changes vs human:
  human_siglip_only [human.bigbuckbunny.1] 0.50 -> 1.00  River
  human_siglip_only [human.bigbuckbunny.2] 0.25 -> 0.33  Bird Chirping
  human_siglip_only [human.bigbuckbunny.6] 0.00 -> 0.33  Big Buck Bunny admires flying Butterfly
  human_siglip_only [human.bigbuckbunny.8] 0.00 -> 0.33  Big Bucky Bunny gets hit with acorns
  human_siglip_only [human.bigbuckbunny.9] 0.50 -> 1.00  Big Buck Bunny shoots bow and arrow
  human_siglip_only [human.mit_amortized.1] 0.50 -> 0.00  Amortized Analysis Explained
  human_siglip_only [human.mit_amortized.3] 0.33 -> 0.00  Recap of Amortized Algorithms
  human_siglip_only [human.mit_asymptotic.2] 0.50 -> 0.00  Professor answers questions about substitution method
  human_siglip_only [human.mit_asymptotic.3] 1.00 -> 0.33  Example of recursion-tree method
  human_siglip_only [human.mit_imagenet_cnn.1] 1.00 -> 0.00  progress of deep learning is based on neural network competi
  human_siglip_only [human.mit_imagenet_cnn.2] 1.00 -> 0.00  Overfitting reduction
  human_siglip_only [human.mit_redblack.2] 1.00 -> 0.25  RBT Insert algorithm
  human_siglip_only [human.mit_redblack.3] 1.00 -> 0.50  BST rotation procedure
  human_siglip_only [human.mit_streams.4] 1.00 -> 0.00  Iterative factorial method
  human_siglip_only [human.mit_streams.6] 0.50 -> 1.00  Professor explains functional programming with example of ra
  human_siglip_only [human.spring.2] 0.11 -> 0.17  Dog fetches tree branch
  human_siglip_only [human.tool_grab_only.2] 0.20 -> 1.00  Robot opens door
   human_no_visual [human.bigbuckbunny.1] 0.50 -> 0.00  River
   human_no_visual [human.bigbuckbunny.2] 0.25 -> 0.00  Bird Chirping
   human_no_visual [human.bigbuckbunny.5] 1.00 -> 0.00  Big Buck Bunny smells flowers
   human_no_visual [human.bigbuckbunny.9] 0.50 -> 0.00  Big Buck Bunny shoots bow and arrow
   human_no_visual [human.mit_amortized.1] 0.50 -> 1.00  Amortized Analysis Explained
   human_no_visual [human.mit_amortized.3] 0.33 -> 1.00  Recap of Amortized Algorithms
   human_no_visual [human.mit_asymptotic.3] 1.00 -> 0.50  Example of recursion-tree method
   human_no_visual [human.mit_redblack.3] 1.00 -> 0.50  BST rotation procedure
   human_no_visual [human.mit_streams.5] 1.00 -> 0.50  Professor introduces functional programming
   human_no_visual [human.mit_streams.6] 0.50 -> 0.00  Professor explains functional programming with example of ra
   human_no_visual [human.spring.1] 1.00 -> 0.00  Beautiful Mountains
   human_no_visual [human.spring.2] 0.11 -> 0.00  Dog fetches tree branch
   human_no_visual [human.spring.3] 1.00 -> 0.00  Dog gets rewarded with treat
   human_no_visual [human.spring.4] 1.00 -> 0.00  Dog and girl walk down mountain
   human_no_visual [human.spring.5] 0.33 -> 0.00  Dog and girl walk through spooky forest
   human_no_visual [human.tool_grab_only.2] 0.20 -> 0.00  Robot opens door
   human_no_visual [human.tool_grab_only.3] 1.00 -> 0.25  robot checks grasp
   human_no_rerank [human.bigbuckbunny.2] 0.25 -> 0.20  Bird Chirping
   human_no_rerank [human.bigbuckbunny.9] 0.50 -> 1.00  Big Buck Bunny shoots bow and arrow
   human_no_rerank [human.mit_amortized.1] 0.50 -> 0.33  Amortized Analysis Explained
   human_no_rerank [human.mit_amortized.3] 0.33 -> 0.00  Recap of Amortized Algorithms
   human_no_rerank [human.mit_asymptotic.2] 0.50 -> 0.33  Professor answers questions about substitution method
   human_no_rerank [human.mit_asymptotic.3] 1.00 -> 0.50  Example of recursion-tree method
   human_no_rerank [human.mit_redblack.3] 1.00 -> 0.50  BST rotation procedure
   human_no_rerank [human.spring.2] 0.11 -> 0.14  Dog fetches tree branch
   human_no_rerank [human.tool_grab_only.2] 0.20 -> 0.33  Robot opens door
   human_no_rerank [human.underactuated_robotics.4] 0.00 -> 0.50  under actuation is needed for robotics research
   human_text_only [human.bigbuckbunny.1] 0.50 -> 0.00  River
   human_text_only [human.bigbuckbunny.2] 0.25 -> 0.00  Bird Chirping
   human_text_only [human.bigbuckbunny.5] 1.00 -> 0.00  Big Buck Bunny smells flowers
   human_text_only [human.bigbuckbunny.9] 0.50 -> 0.00  Big Buck Bunny shoots bow and arrow
   human_text_only [human.mit_amortized.1] 0.50 -> 0.00  Amortized Analysis Explained
   human_text_only [human.mit_amortized.3] 0.33 -> 1.00  Recap of Amortized Algorithms
   human_text_only [human.mit_streams.3] 1.00 -> 0.00  Professor explains add streams
   human_text_only [human.mit_streams.5] 1.00 -> 0.50  Professor introduces functional programming
   human_text_only [human.spring.1] 1.00 -> 0.00  Beautiful Mountains
   human_text_only [human.spring.2] 0.11 -> 0.00  Dog fetches tree branch
   human_text_only [human.spring.3] 1.00 -> 0.00  Dog gets rewarded with treat
   human_text_only [human.spring.4] 1.00 -> 0.00  Dog and girl walk down mountain
   human_text_only [human.spring.5] 0.33 -> 0.00  Dog and girl walk through spooky forest
   human_text_only [human.tool_grab_only.2] 0.20 -> 0.00  Robot opens door
   human_text_only [human.tool_grab_only.3] 1.00 -> 0.00  robot checks grasp
       human__bm25 [human.bigbuckbunny.1] 0.50 -> 0.00  River
       human__bm25 [human.bigbuckbunny.2] 0.25 -> 0.00  Bird Chirping
       human__bm25 [human.bigbuckbunny.5] 1.00 -> 0.00  Big Buck Bunny smells flowers
       human__bm25 [human.bigbuckbunny.9] 0.50 -> 0.00  Big Buck Bunny shoots bow and arrow
       human__bm25 [human.mit_amortized.1] 0.50 -> 1.00  Amortized Analysis Explained
       human__bm25 [human.mit_amortized.3] 0.33 -> 0.17  Recap of Amortized Algorithms
       human__bm25 [human.mit_asymptotic.1] 0.00 -> 1.00  Professor makes joke about his strength
       human__bm25 [human.mit_asymptotic.2] 0.50 -> 1.00  Professor answers questions about substitution method
       human__bm25 [human.mit_redblack.3] 1.00 -> 0.17  BST rotation procedure
       human__bm25 [human.mit_streams.2] 1.00 -> 0.25  procedure to print stream
       human__bm25 [human.mit_streams.6] 0.50 -> 1.00  Professor explains functional programming with example of ra
       human__bm25 [human.spring.1] 1.00 -> 0.00  Beautiful Mountains
       human__bm25 [human.spring.2] 0.11 -> 0.00  Dog fetches tree branch
       human__bm25 [human.spring.3] 1.00 -> 0.00  Dog gets rewarded with treat
       human__bm25 [human.spring.4] 1.00 -> 0.00  Dog and girl walk down mountain
       human__bm25 [human.spring.5] 0.33 -> 0.00  Dog and girl walk through spooky forest
       human__bm25 [human.tool_grab_only.2] 0.20 -> 0.00  Robot opens door
       human__bm25 [human.tool_grab_only.3] 1.00 -> 0.33  robot checks grasp
       human__bm25 [human.underactuated_robotics.4] 0.00 -> 0.20  under actuation is needed for robotics research
  human__oracle_segment [human.bigbuckbunny.1] 0.50 -> 1.00  River
  human__oracle_segment [human.bigbuckbunny.10] 0.00 -> 1.00  Bird gets hit in head by acord
  human__oracle_segment [human.bigbuckbunny.2] 0.25 -> 1.00  Bird Chirping
  human__oracle_segment [human.bigbuckbunny.3] 0.00 -> 1.00  Big Buck Bunny sleeping in home
  human__oracle_segment [human.bigbuckbunny.4] 0.00 -> 1.00  Big Buck Bunny wakes up
  human__oracle_segment [human.bigbuckbunny.6] 0.00 -> 1.00  Big Buck Bunny admires flying Butterfly
  human__oracle_segment [human.bigbuckbunny.7] 0.00 -> 1.00  Big Buck Bunny chases butterfly
  human__oracle_segment [human.bigbuckbunny.8] 0.00 -> 1.00  Big Bucky Bunny gets hit with acorns
  human__oracle_segment [human.bigbuckbunny.9] 0.50 -> 1.00  Big Buck Bunny shoots bow and arrow
  human__oracle_segment [human.mit_amortized.1] 0.50 -> 1.00  Amortized Analysis Explained
  human__oracle_segment [human.mit_amortized.3] 0.33 -> 1.00  Recap of Amortized Algorithms
  human__oracle_segment [human.mit_asymptotic.1] 0.00 -> 1.00  Professor makes joke about his strength
  human__oracle_segment [human.mit_asymptotic.2] 0.50 -> 1.00  Professor answers questions about substitution method
  human__oracle_segment [human.mit_asymptotic.4] 0.00 -> 1.00  Case 3 of recursion tree method
  human__oracle_segment [human.mit_redblack.1] 0.00 -> 1.00  Rotation example of red black tree
  human__oracle_segment [human.mit_streams.6] 0.50 -> 1.00  Professor explains functional programming with example of ra
  human__oracle_segment [human.spring.2] 0.11 -> 1.00  Dog fetches tree branch
  human__oracle_segment [human.spring.5] 0.33 -> 1.00  Dog and girl walk through spooky forest
  human__oracle_segment [human.spring.6] 0.00 -> 1.00  girls hits mysterious magical object
  human__oracle_segment [human.tool_grab_only.1] 0.00 -> 1.00  Robot unscrews
  human__oracle_segment [human.tool_grab_only.2] 0.20 -> 1.00  Robot opens door
  human__oracle_segment [human.underactuated_robotics.2] 0.00 -> 1.00  Underactuated Explanation
  human__oracle_segment [human.underactuated_robotics.3] 0.00 -> 1.00  unknown model explanation
  human__oracle_segment [human.underactuated_robotics.4] 0.00 -> 1.00  under actuation is needed for robotics research
     human__random [human.bigbuckbunny.1] 0.50 -> 0.00  River
     human__random [human.bigbuckbunny.10] 0.00 -> 0.01  Bird gets hit in head by acord
     human__random [human.bigbuckbunny.2] 0.25 -> 0.01  Bird Chirping
     human__random [human.bigbuckbunny.5] 1.00 -> 0.00  Big Buck Bunny smells flowers
     human__random [human.bigbuckbunny.6] 0.00 -> 0.00  Big Buck Bunny admires flying Butterfly
     human__random [human.bigbuckbunny.7] 0.00 -> 0.01  Big Buck Bunny chases butterfly
     human__random [human.bigbuckbunny.8] 0.00 -> 0.00  Big Bucky Bunny gets hit with acorns
     human__random [human.bigbuckbunny.9] 0.50 -> 0.00  Big Buck Bunny shoots bow and arrow
     human__random [human.mit_amortized.1] 0.50 -> 0.01  Amortized Analysis Explained
     human__random [human.mit_amortized.2] 1.00 -> 0.01  3 types of Amortized arguments
     human__random [human.mit_amortized.3] 0.33 -> 0.06  Recap of Amortized Algorithms
     human__random [human.mit_asymptotic.2] 0.50 -> 0.01  Professor answers questions about substitution method
     human__random [human.mit_asymptotic.3] 1.00 -> 0.01  Example of recursion-tree method
     human__random [human.mit_asymptotic.4] 0.00 -> 0.00  Case 3 of recursion tree method
     human__random [human.mit_imagenet_cnn.1] 1.00 -> 0.00  progress of deep learning is based on neural network competi
     human__random [human.mit_imagenet_cnn.2] 1.00 -> 0.01  Overfitting reduction
     human__random [human.mit_redblack.1] 0.00 -> 0.01  Rotation example of red black tree
     human__random [human.mit_redblack.2] 1.00 -> 0.02  RBT Insert algorithm
     human__random [human.mit_redblack.3] 1.00 -> 0.01  BST rotation procedure
     human__random [human.mit_streams.1] 1.00 -> 0.00  How to find nth element of a stream
     human__random [human.mit_streams.2] 1.00 -> 0.00  procedure to print stream
     human__random [human.mit_streams.3] 1.00 -> 0.01  Professor explains add streams
     human__random [human.mit_streams.4] 1.00 -> 0.02  Iterative factorial method
     human__random [human.mit_streams.5] 1.00 -> 0.00  Professor introduces functional programming
     human__random [human.mit_streams.6] 0.50 -> 0.01  Professor explains functional programming with example of ra
     human__random [human.spring.1] 1.00 -> 0.00  Beautiful Mountains
     human__random [human.spring.2] 0.11 -> 0.00  Dog fetches tree branch
     human__random [human.spring.3] 1.00 -> 0.00  Dog gets rewarded with treat
     human__random [human.spring.4] 1.00 -> 0.00  Dog and girl walk down mountain
     human__random [human.spring.5] 0.33 -> 0.00  Dog and girl walk through spooky forest
     human__random [human.spring.6] 0.00 -> 0.00  girls hits mysterious magical object
     human__random [human.tool_grab_only.2] 0.20 -> 0.01  Robot opens door
     human__random [human.tool_grab_only.3] 1.00 -> 0.00  robot checks grasp
     human__random [human.underactuated_robotics.1] 1.00 -> 0.01  Fish swimming upstream example
     human__random [human.underactuated_robotics.2] 0.00 -> 0.02  Underactuated Explanation
     human__random [human.underactuated_robotics.3] 0.00 -> 0.02  unknown model explanation
     human__random [human.underactuated_robotics.4] 0.00 -> 0.00  under actuation is needed for robotics research
