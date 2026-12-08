! corpus_dense_v10 vs corpus_plus_dense_lane_no_rerank: code differs: c716125 -> 4952619 (treated as the treatment)

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| corpus_dense_v10 | 0.475 | 0.295 | 0.212 | 0.492 | 0.309 | 0.193 | 0.276 | 0.547 | 0.603 | 0.479 | 364 |
| corpus_dense_v10_plus_dense_lane | 0.537 | 0.356 | 0.258 | 0.508 | 0.355 | 0.222 | 0.339 | 0.560 | 0.608 | 0.521 | 393 |
| corpus_plus_dense_lane_no_rerank | 0.520 | 0.356 | 0.258 | 0.508 | 0.355 | 0.222 | 0.338 | 0.551 | 0.599 | 0.511 | 183 |
| corpus_exhaustive_dense_only | 0.547 | 0.364 | 0.273 | 0.485 | 0.365 | 0.234 | 0.381 | 0.541 | 0.614 | 0.537 | 154 |
| corpus_segment | 0.553 | 0.099 | 0.030 | 0.167 | 0.070 | 0.024 | 0.310 | 0.516 | 0.590 | 0.497 | 314 |

Paired bootstrap vs corpus_dense_v10 (10k resamples; Holm-Bonferroni over all 16 deltas below, * = adjusted p < 0.05):
  corpus_dense_v10_plus_dense_lane  Δmrr +0.062  [95% CI +0.028, +0.102]  p=0.0002 p_holm=0.0026  n=132 *
  corpus_dense_v10_plus_dense_lane  Δrecall@5 +0.013  [95% CI -0.020, +0.047]  p=0.4590 p_holm=1.0000  n=132
  corpus_dense_v10_plus_dense_lane  Δr1@0.5 +0.061  [95% CI +0.023, +0.106]  p=0.0004 p_holm=0.0048  n=132 *
  corpus_dense_v10_plus_dense_lane  Δmap +0.029  [95% CI +0.010, +0.052]  p=0.0004 p_holm=0.0048  n=132 *
  corpus_plus_dense_lane_no_rerank  Δmrr +0.045  [95% CI +0.004, +0.089]  p=0.0302 p_holm=0.1510  n=132
  corpus_plus_dense_lane_no_rerank  Δrecall@5 +0.004  [95% CI -0.033, +0.040]  p=0.8252 p_holm=1.0000  n=132
  corpus_plus_dense_lane_no_rerank  Δr1@0.5 +0.061  [95% CI +0.023, +0.106]  p=0.0004 p_holm=0.0048  n=132 *
  corpus_plus_dense_lane_no_rerank  Δmap +0.029  [95% CI +0.010, +0.052]  p=0.0004 p_holm=0.0048  n=132 *
  corpus_exhaustive_dense_only  Δmrr +0.072  [95% CI +0.014, +0.132]  p=0.0138 p_holm=0.0966  n=132
  corpus_exhaustive_dense_only  Δrecall@5 -0.006  [95% CI -0.062, +0.051]  p=0.8462 p_holm=1.0000  n=132
  corpus_exhaustive_dense_only  Δr1@0.5 +0.068  [95% CI +0.015, +0.129]  p=0.0152 p_holm=0.0966  n=132
  corpus_exhaustive_dense_only  Δmap +0.042  [95% CI +0.014, +0.073]  p=0.0014 p_holm=0.0112  n=132 *
        corpus_segment  Δmrr +0.078  [95% CI +0.051, +0.107]  p=0.0000 p_holm=0.0000  n=132 *
        corpus_segment  Δrecall@5 -0.032  [95% CI -0.070, +0.007]  p=0.1076 p_holm=0.4304  n=132
        corpus_segment  Δr1@0.5 -0.197  [95% CI -0.273, -0.129]  p=0.0000 p_holm=0.0000  n=132 *
        corpus_segment  Δmap -0.169  [95% CI -0.219, -0.123]  p=0.0000 p_holm=0.0000  n=132 *

Per-group deltas below are exploratory: unadjusted 95% CIs, no significance claimed.

### all

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| corpus_dense_v10 | 0.475 | 0.295 | 0.212 | 0.492 | 0.309 | 0.193 | 0.276 | 0.547 | 0.603 | 0.479 | 364 |
| corpus_dense_v10_plus_dense_lane | 0.537 | 0.356 | 0.258 | 0.508 | 0.355 | 0.222 | 0.339 | 0.560 | 0.608 | 0.521 | 393 |
| corpus_plus_dense_lane_no_rerank | 0.520 | 0.356 | 0.258 | 0.508 | 0.355 | 0.222 | 0.338 | 0.551 | 0.599 | 0.511 | 183 |
| corpus_exhaustive_dense_only | 0.547 | 0.364 | 0.273 | 0.485 | 0.365 | 0.234 | 0.381 | 0.541 | 0.614 | 0.537 | 154 |
| corpus_segment | 0.553 | 0.099 | 0.030 | 0.167 | 0.070 | 0.024 | 0.310 | 0.516 | 0.590 | 0.497 | 314 |
  corpus_dense_v10_plus_dense_lane  Δmrr +0.062  [95% CI +0.028, +0.102]  n=132
  corpus_plus_dense_lane_no_rerank  Δmrr +0.045  [95% CI +0.004, +0.089]  n=132
  corpus_exhaustive_dense_only  Δmrr +0.072  [95% CI +0.014, +0.132]  n=132
        corpus_segment  Δmrr +0.078  [95% CI +0.051, +0.107]  n=132

Per-query MRR changes vs corpus_dense_v10:
  corpus_dense_v10_plus_dense_lane [5775] 0.25 -> 1.00  Woman in pink sari drinks a cocktail.
  corpus_dense_v10_plus_dense_lane [5923] 0.25 -> 1.00  A man is dipping his feet into the water of a river with fis
  corpus_dense_v10_plus_dense_lane [3403] 0.25 -> 0.00  Couples having fun and sharing some cool scenes
  corpus_dense_v10_plus_dense_lane [7309] 0.25 -> 1.00  A man sets his drone on the ground and prepares to fly it.
  corpus_dense_v10_plus_dense_lane [3898] 0.25 -> 1.00  A lady cuddling her dogs at outdoors
  corpus_dense_v10_plus_dense_lane [582] 0.33 -> 0.11  vlogger is pointing to tea mugs.
  corpus_dense_v10_plus_dense_lane [2469] 0.10 -> 0.00  Girl having some healthy breakfast
  corpus_dense_v10_plus_dense_lane [1505] 0.10 -> 0.00  A woman talks about yoga and leads people through breathing 
  corpus_dense_v10_plus_dense_lane [344] 0.14 -> 0.25  People are doing tricks on surfboards.
  corpus_dense_v10_plus_dense_lane [3498] 0.25 -> 1.00  A lady checking out a pamphlet of a visitor attraction
  corpus_dense_v10_plus_dense_lane [5469] 0.25 -> 1.00  Man in white top sits on a park bench.
  corpus_dense_v10_plus_dense_lane [919] 0.25 -> 1.00  Baby is wrapped in the stroller inside.
  corpus_dense_v10_plus_dense_lane [6480] 0.33 -> 0.17  Two sisters fly to Fiji.
  corpus_dense_v10_plus_dense_lane [4672] 0.00 -> 0.10  Tourist girl having fun and sharing amazing scenes from Indo
  corpus_dense_v10_plus_dense_lane [4540] 0.14 -> 0.25  A group of people are sailing on a boat.
  corpus_dense_v10_plus_dense_lane [2355] 0.25 -> 1.00  A panel is talking in a auditorium.
  corpus_dense_v10_plus_dense_lane [8135] 0.00 -> 0.25  Woman carries a baby while walking.
  corpus_dense_v10_plus_dense_lane [4287] 0.25 -> 1.00  Indian woman inside a car with her seat belt on, talking to 
  corpus_dense_v10_plus_dense_lane [5406] 0.00 -> 0.10  Friends receive their food from the waiter and eat it during
  corpus_dense_v10_plus_dense_lane [10066] 0.25 -> 1.00  An explosion sends a cloud of dust and smoke into the air in
  corpus_dense_v10_plus_dense_lane [3530] 0.10 -> 0.25  A girl doing her face make up
  corpus_dense_v10_plus_dense_lane [3035] 0.25 -> 1.00  Masked man drives while his friend wears a mask under his ch
  corpus_plus_dense_lane_no_rerank [1970] 0.50 -> 0.00  A group of young people check into their AirBnB... and love 
  corpus_plus_dense_lane_no_rerank [5775] 0.25 -> 1.00  Woman in pink sari drinks a cocktail.
  corpus_plus_dense_lane_no_rerank [5923] 0.25 -> 1.00  A man is dipping his feet into the water of a river with fis
  corpus_plus_dense_lane_no_rerank [3403] 0.25 -> 0.00  Couples having fun and sharing some cool scenes
  corpus_plus_dense_lane_no_rerank [7309] 0.25 -> 1.00  A man sets his drone on the ground and prepares to fly it.
  corpus_plus_dense_lane_no_rerank [3898] 0.25 -> 1.00  A lady cuddling her dogs at outdoors
  corpus_plus_dense_lane_no_rerank [5209] 1.00 -> 0.25  Teams play in ping pong tournament.
  corpus_plus_dense_lane_no_rerank [582] 0.33 -> 0.11  vlogger is pointing to tea mugs.
  corpus_plus_dense_lane_no_rerank [2469] 0.10 -> 0.00  Girl having some healthy breakfast
  corpus_plus_dense_lane_no_rerank [1505] 0.10 -> 0.00  A woman talks about yoga and leads people through breathing 
  corpus_plus_dense_lane_no_rerank [344] 0.14 -> 0.25  People are doing tricks on surfboards.
  corpus_plus_dense_lane_no_rerank [3498] 0.25 -> 1.00  A lady checking out a pamphlet of a visitor attraction
  corpus_plus_dense_lane_no_rerank [5469] 0.25 -> 1.00  Man in white top sits on a park bench.
  corpus_plus_dense_lane_no_rerank [919] 0.25 -> 1.00  Baby is wrapped in the stroller inside.
  corpus_plus_dense_lane_no_rerank [6480] 0.33 -> 0.17  Two sisters fly to Fiji.
  corpus_plus_dense_lane_no_rerank [4672] 0.00 -> 0.10  Tourist girl having fun and sharing amazing scenes from Indo
  corpus_plus_dense_lane_no_rerank [4540] 0.14 -> 0.25  A group of people are sailing on a boat.
  corpus_plus_dense_lane_no_rerank [2355] 0.25 -> 1.00  A panel is talking in a auditorium.
  corpus_plus_dense_lane_no_rerank [8135] 0.00 -> 0.25  Woman carries a baby while walking.
  corpus_plus_dense_lane_no_rerank [2232] 1.00 -> 0.00  Human nature to compare things
  corpus_plus_dense_lane_no_rerank [4287] 0.25 -> 1.00  Indian woman inside a car with her seat belt on, talking to 
  corpus_plus_dense_lane_no_rerank [5406] 0.00 -> 0.10  Friends receive their food from the waiter and eat it during
  corpus_plus_dense_lane_no_rerank [10066] 0.25 -> 1.00  An explosion sends a cloud of dust and smoke into the air in
  corpus_plus_dense_lane_no_rerank [3530] 0.10 -> 0.25  A girl doing her face make up
  corpus_plus_dense_lane_no_rerank [3035] 0.25 -> 1.00  Masked man drives while his friend wears a mask under his ch
  corpus_exhaustive_dense_only [1970] 0.50 -> 0.00  A group of young people check into their AirBnB... and love 
  corpus_exhaustive_dense_only [5775] 0.25 -> 1.00  Woman in pink sari drinks a cocktail.
  corpus_exhaustive_dense_only [5923] 0.25 -> 1.00  A man is dipping his feet into the water of a river with fis
  corpus_exhaustive_dense_only [3403] 0.25 -> 0.00  Couples having fun and sharing some cool scenes
  corpus_exhaustive_dense_only [4240] 1.00 -> 0.25  The dashboard of the car when it's driving.
  corpus_exhaustive_dense_only [7309] 0.25 -> 1.00  A man sets his drone on the ground and prepares to fly it.
  corpus_exhaustive_dense_only [6084] 0.25 -> 0.00  Vlogger fills their car up with gas.
  corpus_exhaustive_dense_only [2374] 1.00 -> 0.14  Woman talks to the camera from the tallest floor of a buildi
  corpus_exhaustive_dense_only [657] 1.00 -> 0.25  Woman enters a hotel room and shows it off.
  corpus_exhaustive_dense_only [3898] 0.25 -> 1.00  A lady cuddling her dogs at outdoors
  corpus_exhaustive_dense_only [5209] 1.00 -> 0.25  Teams play in ping pong tournament.
  corpus_exhaustive_dense_only [8327] 0.12 -> 0.20  Two table tennis players are playing an intense game with ea
  corpus_exhaustive_dense_only [4982] 0.00 -> 0.11  Woman is reading a book.
  corpus_exhaustive_dense_only [582] 0.33 -> 0.00  vlogger is pointing to tea mugs.
  corpus_exhaustive_dense_only [2469] 0.10 -> 0.00  Girl having some healthy breakfast
  corpus_exhaustive_dense_only [1505] 0.10 -> 0.00  A woman talks about yoga and leads people through breathing 
  corpus_exhaustive_dense_only [344] 0.14 -> 0.00  People are doing tricks on surfboards.
  corpus_exhaustive_dense_only [9690] 0.25 -> 0.14  Man in blue suit talks in front of a castle.
  corpus_exhaustive_dense_only [5469] 0.25 -> 1.00  Man in white top sits on a park bench.
  corpus_exhaustive_dense_only [919] 0.25 -> 1.00  Baby is wrapped in the stroller inside.
  corpus_exhaustive_dense_only [9816] 0.00 -> 0.10  Man sits on a desk with a binder in front of time.
  corpus_exhaustive_dense_only [6480] 0.33 -> 0.17  Two sisters fly to Fiji.
  corpus_exhaustive_dense_only [4672] 0.00 -> 0.25  Tourist girl having fun and sharing amazing scenes from Indo
  corpus_exhaustive_dense_only [4540] 0.14 -> 1.00  A group of people are sailing on a boat.
  corpus_exhaustive_dense_only [1365] 0.25 -> 0.10  Indian Girl sharing some beautiful flowers and plants clips
  corpus_exhaustive_dense_only [2355] 0.25 -> 1.00  A panel is talking in a auditorium.
  corpus_exhaustive_dense_only [4509] 0.00 -> 1.00  A woman is petting her very fluffy cat who looks to be sleep
  corpus_exhaustive_dense_only [6518] 0.25 -> 0.14  A woman is sitting in front of a window wearing a very brigh
  corpus_exhaustive_dense_only [9512] 0.00 -> 1.00  A mob of people and polices are fighting against each other.
  corpus_exhaustive_dense_only [2232] 1.00 -> 0.00  Human nature to compare things
  corpus_exhaustive_dense_only [4287] 0.25 -> 1.00  Indian woman inside a car with her seat belt on, talking to 
  corpus_exhaustive_dense_only [5406] 0.00 -> 0.14  Friends receive their food from the waiter and eat it during
  corpus_exhaustive_dense_only [10066] 0.25 -> 1.00  An explosion sends a cloud of dust and smoke into the air in
  corpus_exhaustive_dense_only [525] 0.25 -> 1.00  Two men are looking at tools in Home Depot.
  corpus_exhaustive_dense_only [6939] 0.25 -> 1.00  Blonde man eats shirtless next to his friend.
  corpus_exhaustive_dense_only [3530] 0.10 -> 1.00  A girl doing her face make up
  corpus_exhaustive_dense_only [2323] 0.00 -> 1.00  A girl's day routine on a Saturday
  corpus_exhaustive_dense_only [1390] 0.25 -> 1.00  Display of cups and cakes on a store shelf
  corpus_exhaustive_dense_only [3035] 0.25 -> 1.00  Masked man drives while his friend wears a mask under his ch
  corpus_exhaustive_dense_only [2741] 0.25 -> 1.00  White American Vlogger showing her studio setup
  corpus_exhaustive_dense_only [6794] 0.25 -> 0.14  A video showing cities in Philippines
    corpus_segment [6656] 0.25 -> 0.33  A young woman  in a green jacket films her outfits on the mi
    corpus_segment [1970] 0.50 -> 1.00  A group of young people check into their AirBnB... and love 
    corpus_segment [5775] 0.25 -> 0.50  Woman in pink sari drinks a cocktail.
    corpus_segment [5923] 0.25 -> 0.50  A man is dipping his feet into the water of a river with fis
    corpus_segment [3472] 0.25 -> 0.50  A woman in a stripped top and a cap is talking on different 
    corpus_segment [1950] 0.14 -> 0.00  A couple amazed by the view of the room they checked in
    corpus_segment [7581] 0.00 -> 0.12  People sit behind a desk during a press conference.
    corpus_segment [3403] 0.25 -> 0.50  Couples having fun and sharing some cool scenes
    corpus_segment [2583] 0.00 -> 0.14  Mother showing some peaches to her son and having chat
    corpus_segment [3088] 0.33 -> 1.00  Teen girl does skincare routing on the plane.
    corpus_segment [7309] 0.25 -> 0.33  A man sets his drone on the ground and prepares to fly it.
    corpus_segment [6084] 0.25 -> 0.50  Vlogger fills their car up with gas.
    corpus_segment [2647] 0.50 -> 1.00  Blonde woman holds a makeup brush and palette and applies it
    corpus_segment [3898] 0.25 -> 0.33  A lady cuddling her dogs at outdoors
    corpus_segment [8327] 0.12 -> 0.17  Two table tennis players are playing an intense game with ea
    corpus_segment [582] 0.33 -> 1.00  vlogger is pointing to tea mugs.
    corpus_segment [4237] 0.50 -> 1.00  Display of different foods in Dubai
    corpus_segment [8671] 1.00 -> 0.50  Multiple kids with white tops are playing in back garden.
    corpus_segment [2469] 0.10 -> 0.25  Girl having some healthy breakfast
    corpus_segment [1505] 0.10 -> 0.17  A woman talks about yoga and leads people through breathing 
    corpus_segment [344] 0.14 -> 0.33  People are doing tricks on surfboards.
    corpus_segment [3498] 0.25 -> 0.50  A lady checking out a pamphlet of a visitor attraction
    corpus_segment [10050] 0.33 -> 0.00  A cricket team with a red uniform is celebrating a win on th
    corpus_segment [9690] 0.25 -> 0.50  Man in blue suit talks in front of a castle.
    corpus_segment [5469] 0.25 -> 0.50  Man in white top sits on a park bench.
    corpus_segment [3793] 0.00 -> 0.14  People many kids of foods in a airport.
    corpus_segment [919] 0.25 -> 0.50  Baby is wrapped in the stroller inside.
    corpus_segment [6480] 0.33 -> 1.00  Two sisters fly to Fiji.
    corpus_segment [4672] 0.00 -> 0.17  Tourist girl having fun and sharing amazing scenes from Indo
    corpus_segment [4540] 0.14 -> 0.25  A group of people are sailing on a boat.
    corpus_segment [2302] 0.00 -> 0.25  A view of beach surrounded by mountains in Cape Town
    corpus_segment [1365] 0.25 -> 0.50  Indian Girl sharing some beautiful flowers and plants clips
    corpus_segment [2355] 0.25 -> 0.50  A panel is talking in a auditorium.
    corpus_segment [5826] 0.00 -> 0.12  Man goes shopping for cigars.
    corpus_segment [6518] 0.25 -> 0.50  A woman is sitting in front of a window wearing a very brigh
    corpus_segment [9512] 0.00 -> 0.10  A mob of people and polices are fighting against each other.
    corpus_segment [6546] 0.25 -> 0.50  A man in black t-shirt is talking in front of the camera whi
    corpus_segment [4287] 0.25 -> 0.50  Indian woman inside a car with her seat belt on, talking to 
    corpus_segment [5406] 0.00 -> 0.11  Friends receive their food from the waiter and eat it during
    corpus_segment [10053] 0.50 -> 1.00  Some African people walk together in a large group and atten
    corpus_segment [10066] 0.25 -> 0.50  An explosion sends a cloud of dust and smoke into the air in
    corpus_segment [525] 0.25 -> 0.50  Two men are looking at tools in Home Depot.
    corpus_segment [6939] 0.25 -> 0.50  Blonde man eats shirtless next to his friend.
    corpus_segment [3530] 0.10 -> 0.20  A girl doing her face make up
    corpus_segment [1390] 0.25 -> 0.50  Display of cups and cakes on a store shelf
    corpus_segment [3035] 0.25 -> 0.50  Masked man drives while his friend wears a mask under his ch
    corpus_segment [2741] 0.25 -> 0.50  White American Vlogger showing her studio setup
    corpus_segment [6794] 0.25 -> 0.50  A video showing cities in Philippines
