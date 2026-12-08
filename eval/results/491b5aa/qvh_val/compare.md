! qvh_val vs qvh_val__bm25: effective settings differ: {'llm_enabled': False, 'plan_sources': ['heuristic']} vs {'baseline': 'bm25'}
! qvh_val vs qvh_val__oracle_segment: effective settings differ: {'llm_enabled': False, 'plan_sources': ['heuristic']} vs {'baseline': 'oracle_segment'}
! qvh_val vs qvh_val__random: effective settings differ: {'llm_enabled': False, 'plan_sources': ['heuristic']} vs {'baseline': 'random'}
! qvh_val vs qvh_val__whole_clip: effective settings differ: {'llm_enabled': False, 'plan_sources': ['heuristic']} vs {'baseline': 'whole_clip'}

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| qvh_val | 0.842 | 0.189 | 0.068 | 0.235 | 0.145 | 0.054 | 0.520 | 0.814 | 0.814 | 0.759 | 104 |
| qvh_val_siglip_only | 0.887 | 0.159 | 0.053 | 0.242 | 0.124 | 0.045 | 0.587 | 0.826 | 0.826 | 0.801 | 19 |
| qvh_val_no_rerank | 0.841 | 0.182 | 0.068 | 0.227 | 0.137 | 0.051 | 0.520 | 0.814 | 0.814 | 0.758 | 27 |
| qvh_val_text_only | 0.667 | 0.083 | 0.023 | 0.189 | 0.075 | 0.027 | 0.366 | 0.708 | 0.708 | 0.617 | 21 |
| qvh_val__bm25 | 0.551 | 0.053 | 0.008 | 0.182 | 0.076 | 0.022 | 0.332 | 0.585 | 0.803 | 0.593 | 0.000 |
| qvh_val__oracle_segment | 1.000 | 0.462 | 0.144 | 0.462 | 0.327 | 0.113 | 0.742 | 0.968 | 0.988 | 0.983 | 0.000 |
| qvh_val__random | 0.580 | 0.037 | 0.011 | 0.178 | 0.067 | 0.023 | 0.264 | 0.715 | 0.922 | 0.638 | 0.000 |
| qvh_val__whole_clip | 1.000 | 0.083 | 0.076 | 0.083 | 0.078 | 0.067 | 0.742 | 0.742 | 0.742 | 0.794 | 0.000 |

Paired bootstrap vs qvh_val (10k resamples; Holm-Bonferroni over all 28 deltas below, * = adjusted p < 0.05):
   qvh_val_siglip_only  Δmrr +0.045  [95% CI +0.005, +0.085]  p=0.0266 p_holm=0.2394  n=132
   qvh_val_siglip_only  Δrecall@5 +0.011  [95% CI -0.015, +0.036]  p=0.3782 p_holm=1.0000  n=132
   qvh_val_siglip_only  Δr1@0.5 -0.030  [95% CI -0.083, +0.023]  p=0.3496 p_holm=1.0000  n=132
   qvh_val_siglip_only  Δmap -0.010  [95% CI -0.025, +0.005]  p=0.2052 p_holm=1.0000  n=132
     qvh_val_no_rerank  Δmrr -0.001  [95% CI -0.004, +0.000]  p=0.7208 p_holm=1.0000  n=132
     qvh_val_no_rerank  Δrecall@5 +0.000  [95% CI +0.000, +0.000]  p=1.0000 p_holm=1.0000  n=132
     qvh_val_no_rerank  Δr1@0.5 -0.008  [95% CI -0.023, +0.000]  p=0.7360 p_holm=1.0000  n=132
     qvh_val_no_rerank  Δmap -0.003  [95% CI -0.009, +0.000]  p=0.7360 p_holm=1.0000  n=132
     qvh_val_text_only  Δmrr -0.176  [95% CI -0.238, -0.113]  p=0.0000 p_holm=0.0000  n=132 *
     qvh_val_text_only  Δrecall@5 -0.106  [95% CI -0.172, -0.044]  p=0.0008 p_holm=0.0112  n=132 *
     qvh_val_text_only  Δr1@0.5 -0.106  [95% CI -0.174, -0.045]  p=0.0018 p_holm=0.0216  n=132 *
     qvh_val_text_only  Δmap -0.028  [95% CI -0.047, -0.010]  p=0.0010 p_holm=0.0130  n=132 *
         qvh_val__bm25  Δmrr -0.291  [95% CI -0.369, -0.213]  p=0.0000 p_holm=0.0000  n=132 *
         qvh_val__bm25  Δrecall@5 -0.229  [95% CI -0.310, -0.151]  p=0.0000 p_holm=0.0000  n=132 *
         qvh_val__bm25  Δr1@0.5 -0.136  [95% CI -0.205, -0.068]  p=0.0002 p_holm=0.0032  n=132 *
         qvh_val__bm25  Δmap -0.032  [95% CI -0.053, -0.014]  p=0.0002 p_holm=0.0032  n=132 *
  qvh_val__oracle_segment  Δmrr +0.158  [95% CI +0.111, +0.209]  p=0.0000 p_holm=0.0000  n=132 *
  qvh_val__oracle_segment  Δrecall@5 +0.154  [95% CI +0.111, +0.199]  p=0.0000 p_holm=0.0000  n=132 *
  qvh_val__oracle_segment  Δr1@0.5 +0.273  [95% CI +0.197, +0.348]  p=0.0000 p_holm=0.0000  n=132 *
  qvh_val__oracle_segment  Δmap +0.059  [95% CI +0.040, +0.080]  p=0.0000 p_holm=0.0000  n=132 *
       qvh_val__random  Δmrr -0.262  [95% CI -0.310, -0.213]  p=0.0000 p_holm=0.0000  n=132 *
       qvh_val__random  Δrecall@5 -0.099  [95% CI -0.135, -0.060]  p=0.0000 p_holm=0.0000  n=132 *
       qvh_val__random  Δr1@0.5 -0.152  [95% CI -0.218, -0.091]  p=0.0000 p_holm=0.0000  n=132 *
       qvh_val__random  Δmap -0.031  [95% CI -0.050, -0.014]  p=0.0000 p_holm=0.0000  n=132 *
   qvh_val__whole_clip  Δmrr +0.158  [95% CI +0.111, +0.209]  p=0.0000 p_holm=0.0000  n=132 *
   qvh_val__whole_clip  Δrecall@5 -0.072  [95% CI -0.116, -0.026]  p=0.0032 p_holm=0.0352  n=132 *
   qvh_val__whole_clip  Δr1@0.5 -0.106  [95% CI -0.197, -0.023]  p=0.0182 p_holm=0.1820  n=132
   qvh_val__whole_clip  Δmap +0.013  [95% CI -0.034, +0.062]  p=0.6226 p_holm=1.0000  n=132

Per-group deltas below are exploratory: unadjusted 95% CIs, no significance claimed.

### all

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| qvh_val | 0.842 | 0.189 | 0.068 | 0.235 | 0.145 | 0.054 | 0.520 | 0.814 | 0.814 | 0.759 | 104 |
| qvh_val_siglip_only | 0.887 | 0.159 | 0.053 | 0.242 | 0.124 | 0.045 | 0.587 | 0.826 | 0.826 | 0.801 | 19 |
| qvh_val_no_rerank | 0.841 | 0.182 | 0.068 | 0.227 | 0.137 | 0.051 | 0.520 | 0.814 | 0.814 | 0.758 | 27 |
| qvh_val_text_only | 0.667 | 0.083 | 0.023 | 0.189 | 0.075 | 0.027 | 0.366 | 0.708 | 0.708 | 0.617 | 21 |
| qvh_val__bm25 | 0.551 | 0.053 | 0.008 | 0.182 | 0.076 | 0.022 | 0.332 | 0.585 | 0.803 | 0.593 | 0.000 |
| qvh_val__oracle_segment | 1.000 | 0.462 | 0.144 | 0.462 | 0.327 | 0.113 | 0.742 | 0.968 | 0.988 | 0.983 | 0.000 |
| qvh_val__random | 0.580 | 0.037 | 0.011 | 0.178 | 0.067 | 0.023 | 0.264 | 0.715 | 0.922 | 0.638 | 0.000 |
| qvh_val__whole_clip | 1.000 | 0.083 | 0.076 | 0.083 | 0.078 | 0.067 | 0.742 | 0.742 | 0.742 | 0.794 | 0.000 |
   qvh_val_siglip_only  Δmrr +0.045  [95% CI +0.005, +0.085]  n=132
     qvh_val_no_rerank  Δmrr -0.001  [95% CI -0.004, +0.000]  n=132
     qvh_val_text_only  Δmrr -0.176  [95% CI -0.238, -0.113]  n=132
         qvh_val__bm25  Δmrr -0.291  [95% CI -0.369, -0.213]  n=132
  qvh_val__oracle_segment  Δmrr +0.158  [95% CI +0.111, +0.209]  n=132
       qvh_val__random  Δmrr -0.262  [95% CI -0.310, -0.213]  n=132
   qvh_val__whole_clip  Δmrr +0.158  [95% CI +0.111, +0.209]  n=132

Per-query MRR changes vs qvh_val:
  qvh_val_siglip_only [8294] 1.00 -> 0.50  a woman shows the camera an enamel pin
  qvh_val_siglip_only [5775] 0.50 -> 1.00  Woman in pink sari drinks a cocktail.
  qvh_val_siglip_only [3888] 1.00 -> 0.50  YouTube subscribe button is in the bottom left.
  qvh_val_siglip_only [3370] 0.50 -> 1.00  Two people check out a bakery and eat some of the treats the
  qvh_val_siglip_only [1950] 0.25 -> 0.50  A couple amazed by the view of the room they checked in
  qvh_val_siglip_only [5690] 0.50 -> 0.00  The screen gives their social media handles.
  qvh_val_siglip_only [8420] 0.50 -> 1.00  Footage of two eggs being fried on a small pan
  qvh_val_siglip_only [5450] 0.00 -> 0.33  Man is talking on the same spot of a busy sidewalk.
  qvh_val_siglip_only [3088] 0.25 -> 0.50  Teen girl does skincare routing on the plane.
  qvh_val_siglip_only [7309] 0.33 -> 1.00  A man sets his drone on the ground and prepares to fly it.
  qvh_val_siglip_only [6084] 1.00 -> 0.50  Vlogger fills their car up with gas.
  qvh_val_siglip_only [7002] 1.00 -> 0.50  Man stands behind the woman at the table.
  qvh_val_siglip_only [6992] 0.33 -> 1.00  Woman uses hair spray in her hair then brushes it.
  qvh_val_siglip_only [8327] 1.00 -> 0.50  Two table tennis players are playing an intense game with ea
  qvh_val_siglip_only [4370] 0.50 -> 1.00  Girls sharing some beautiful scenes during the drive
  qvh_val_siglip_only [582] 1.00 -> 0.50  vlogger is pointing to tea mugs.
  qvh_val_siglip_only [7724] 0.33 -> 0.50  A woman in long brown hair is trying on a black hat in a sho
  qvh_val_siglip_only [8671] 1.00 -> 0.50  Multiple kids with white tops are playing in back garden.
  qvh_val_siglip_only [683] 0.50 -> 1.00  Woman picks up makeup from the floor.
  qvh_val_siglip_only [3498] 0.50 -> 1.00  A lady checking out a pamphlet of a visitor attraction
  qvh_val_siglip_only [1136] 0.50 -> 1.00  Two kids and a man walking and carrying suitcases through a 
  qvh_val_siglip_only [6480] 0.20 -> 0.33  Two sisters fly to Fiji.
  qvh_val_siglip_only [2302] 0.50 -> 0.20  A view of beach surrounded by mountains in Cape Town
  qvh_val_siglip_only [4157] 0.50 -> 1.00  Teacher and student writing on a electronic whiteboard
  qvh_val_siglip_only [4509] 0.50 -> 1.00  A woman is petting her very fluffy cat who looks to be sleep
  qvh_val_siglip_only [5826] 0.50 -> 1.00  Man goes shopping for cigars.
  qvh_val_siglip_only [502] 1.00 -> 0.50  A man is talking about the Christmas
  qvh_val_siglip_only [4477] 0.33 -> 1.00  The vlogger gives a tour of their hotel room.
  qvh_val_siglip_only [4927] 0.20 -> 0.50  People are filing out of a bus at night.
  qvh_val_siglip_only [8135] 0.25 -> 0.50  Woman carries a baby while walking.
  qvh_val_siglip_only [5406] 0.50 -> 1.00  Friends receive their food from the waiter and eat it during
  qvh_val_siglip_only [10053] 0.50 -> 1.00  Some African people walk together in a large group and atten
  qvh_val_siglip_only [1046] 0.50 -> 1.00  Man in black leans on a chair.
  qvh_val_siglip_only [2741] 0.50 -> 1.00  White American Vlogger showing her studio setup
  qvh_val_no_rerank [2302] 0.50 -> 0.33  A view of beach surrounded by mountains in Cape Town
  qvh_val_text_only [10022] 1.00 -> 0.50  Black people wearing green outfits are speaking at a press c
  qvh_val_text_only [7066] 1.00 -> 0.33  Vlogger walks past the desert counter.
  qvh_val_text_only [6472] 1.00 -> 0.33  Underwater views of whale sharks and people swimming with th
  qvh_val_text_only [9545] 1.00 -> 0.00  A group of men is walking in a deserted path.
  qvh_val_text_only [5775] 0.50 -> 0.00  Woman in pink sari drinks a cocktail.
  qvh_val_text_only [9842] 1.00 -> 0.50  Two men are walking next to a river.
  qvh_val_text_only [3370] 0.50 -> 1.00  Two people check out a bakery and eat some of the treats the
  qvh_val_text_only [4041] 1.00 -> 0.50  A man in a red tank top is smoking from a bong.
  qvh_val_text_only [9942] 1.00 -> 0.50  The Honorable Jackie Speier is speaking at some sort of conf
  qvh_val_text_only [1950] 0.25 -> 0.33  A couple amazed by the view of the room they checked in
  qvh_val_text_only [5690] 0.50 -> 0.00  The screen gives their social media handles.
  qvh_val_text_only [9056] 0.00 -> 1.00  Woman holds a beer stein and drinks it.
  qvh_val_text_only [8987] 1.00 -> 0.00  women show the Bollywood walk of fame
  qvh_val_text_only [8173] 1.00 -> 0.50  Friends hug each other on the bed.
  qvh_val_text_only [8420] 0.50 -> 0.00  Footage of two eggs being fried on a small pan
  qvh_val_text_only [8824] 1.00 -> 0.25  A couple are talking and showing the food and drink they had
  qvh_val_text_only [3696] 1.00 -> 0.50  A young man standing in front of a whiteboard teaching a cla
  qvh_val_text_only [5450] 0.00 -> 0.50  Man is talking on the same spot of a busy sidewalk.
  qvh_val_text_only [8255] 1.00 -> 0.33  A young girl with glasses and a hat is recording herself whi
  qvh_val_text_only [3088] 0.25 -> 0.00  Teen girl does skincare routing on the plane.
  qvh_val_text_only [7309] 0.33 -> 0.25  A man sets his drone on the ground and prepares to fly it.
  qvh_val_text_only [7002] 1.00 -> 0.25  Man stands behind the woman at the table.
  qvh_val_text_only [6992] 0.33 -> 0.50  Woman uses hair spray in her hair then brushes it.
  qvh_val_text_only [8327] 1.00 -> 0.50  Two table tennis players are playing an intense game with ea
  qvh_val_text_only [4370] 0.50 -> 0.33  Girls sharing some beautiful scenes during the drive
  qvh_val_text_only [536] 1.00 -> 0.00  A couple of shirtless rappers are performing on a red stage.
  qvh_val_text_only [4982] 1.00 -> 0.33  Woman is reading a book.
  qvh_val_text_only [582] 1.00 -> 0.50  vlogger is pointing to tea mugs.
  qvh_val_text_only [3739] 1.00 -> 0.50  Man with curly hair speaks directly to camera.
  qvh_val_text_only [7724] 0.33 -> 0.00  A woman in long brown hair is trying on a black hat in a sho
  qvh_val_text_only [4973] 1.00 -> 0.00  A woman in white is holding up a black swewater with white s
  qvh_val_text_only [344] 1.00 -> 0.33  People are doing tricks on surfboards.
  qvh_val_text_only [3498] 0.50 -> 0.25  A lady checking out a pamphlet of a visitor attraction
  qvh_val_text_only [9988] 1.00 -> 0.50  Man in pink top navigates a building in rubble.
  qvh_val_text_only [7338] 1.00 -> 0.00  Security members wearing red vest stand in a row beside fans
  qvh_val_text_only [3793] 0.50 -> 0.33  People many kids of foods in a airport.
  qvh_val_text_only [7285] 1.00 -> 0.25  A man in white is browsing through clothes at a department s
  qvh_val_text_only [1136] 0.50 -> 1.00  Two kids and a man walking and carrying suitcases through a 
  qvh_val_text_only [9816] 1.00 -> 0.33  Man sits on a desk with a binder in front of time.
  qvh_val_text_only [6480] 0.20 -> 1.00  Two sisters fly to Fiji.
  qvh_val_text_only [4540] 1.00 -> 0.50  A group of people are sailing on a boat.
  qvh_val_text_only [2302] 0.50 -> 0.33  A view of beach surrounded by mountains in Cape Town
  qvh_val_text_only [4157] 0.50 -> 1.00  Teacher and student writing on a electronic whiteboard
  qvh_val_text_only [401] 1.00 -> 0.33  A man in a blue baseball cap is sitting while his son hangs 
  qvh_val_text_only [4509] 0.50 -> 0.00  A woman is petting her very fluffy cat who looks to be sleep
  qvh_val_text_only [2435] 1.00 -> 0.25  Man is wearing a yellow blanket around himself.
  qvh_val_text_only [6518] 1.00 -> 0.50  A woman is sitting in front of a window wearing a very brigh
  qvh_val_text_only [4378] 1.00 -> 0.25  A dash cam view of the car drive at night.
  qvh_val_text_only [7671] 1.00 -> 0.50  People are hanging out at the beach.
  qvh_val_text_only [4477] 0.33 -> 0.00  The vlogger gives a tour of their hotel room.
  qvh_val_text_only [4927] 0.20 -> 0.50  People are filing out of a bus at night.
  qvh_val_text_only [8135] 0.25 -> 0.00  Woman carries a baby while walking.
  qvh_val_text_only [4287] 1.00 -> 0.50  Indian woman inside a car with her seat belt on, talking to 
  qvh_val_text_only [5406] 0.50 -> 0.33  Friends receive their food from the waiter and eat it during
  qvh_val_text_only [10066] 1.00 -> 0.00  An explosion sends a cloud of dust and smoke into the air in
  qvh_val_text_only [8872] 1.00 -> 0.50  Two boys are eating and talking
  qvh_val_text_only [1018] 1.00 -> 0.50  Blonde woman travels in a canoe.
  qvh_val_text_only [2323] 0.20 -> 0.25  A girl's day routine on a Saturday
  qvh_val_text_only [1046] 0.50 -> 1.00  Man in black leans on a chair.
  qvh_val_text_only [7990] 0.50 -> 0.00  A view from the window as the plane accelerates and takes of
  qvh_val_text_only [10150] 1.00 -> 0.00  Black and white photo of a man indicating we are listening t
     qvh_val__bm25 [10022] 1.00 -> 0.00  Black people wearing green outfits are speaking at a press c
     qvh_val__bm25 [6288] 1.00 -> 0.14  A black man in a red sweater is sprawling around in bed.
     qvh_val__bm25 [5238] 1.00 -> 0.50  An woman in a black mask is shopping in a department store w
     qvh_val__bm25 [1586] 1.00 -> 0.33  A girl doing her face make up
     qvh_val__bm25 [7066] 1.00 -> 0.20  Vlogger walks past the desert counter.
     qvh_val__bm25 [6472] 1.00 -> 0.33  Underwater views of whale sharks and people swimming with th
     qvh_val__bm25 [9545] 1.00 -> 0.10  A group of men is walking in a deserted path.
     qvh_val__bm25 [5775] 0.50 -> 0.25  Woman in pink sari drinks a cocktail.
     qvh_val__bm25 [9842] 1.00 -> 0.50  Two men are walking next to a river.
     qvh_val__bm25 [1271] 1.00 -> 0.12  A boy and girl interact with a clown in a mall.
     qvh_val__bm25 [3370] 0.50 -> 0.10  Two people check out a bakery and eat some of the treats the
     qvh_val__bm25 [4041] 1.00 -> 0.25  A man in a red tank top is smoking from a bong.
     qvh_val__bm25 [3472] 1.00 -> 0.50  A woman in a stripped top and a cap is talking on different 
     qvh_val__bm25 [4112] 1.00 -> 0.14  Vlogger gives a tour of the bathroom.
     qvh_val__bm25 [1950] 0.25 -> 1.00  A couple amazed by the view of the room they checked in
     qvh_val__bm25 [5690] 0.50 -> 0.00  The screen gives their social media handles.
     qvh_val__bm25 [8173] 1.00 -> 0.00  Friends hug each other on the bed.
     qvh_val__bm25 [7581] 1.00 -> 0.12  People sit behind a desk during a press conference.
     qvh_val__bm25 [8420] 0.50 -> 1.00  Footage of two eggs being fried on a small pan
     qvh_val__bm25 [3696] 1.00 -> 0.00  A young man standing in front of a whiteboard teaching a cla
     qvh_val__bm25 [5450] 0.00 -> 1.00  Man is talking on the same spot of a busy sidewalk.
     qvh_val__bm25 [3403] 1.00 -> 0.11  Couples having fun and sharing some cool scenes
     qvh_val__bm25 [9590] 1.00 -> 0.00  A animation is showing sacks of money dropping down alongsid
     qvh_val__bm25 [3088] 0.25 -> 0.50  Teen girl does skincare routing on the plane.
     qvh_val__bm25 [7309] 0.33 -> 0.00  A man sets his drone on the ground and prepares to fly it.
     qvh_val__bm25 [6316] 1.00 -> 0.50  A woman holding a camera and then putting it inside a backpa
     qvh_val__bm25 [6084] 1.00 -> 0.50  Vlogger fills their car up with gas.
     qvh_val__bm25 [2374] 1.00 -> 0.12  Woman talks to the camera from the tallest floor of a buildi
     qvh_val__bm25 [7002] 1.00 -> 0.11  Man stands behind the woman at the table.
     qvh_val__bm25 [6992] 0.33 -> 0.20  Woman uses hair spray in her hair then brushes it.
     qvh_val__bm25 [5209] 1.00 -> 0.50  Teams play in ping pong tournament.
     qvh_val__bm25 [4370] 0.50 -> 1.00  Girls sharing some beautiful scenes during the drive
     qvh_val__bm25 [536] 1.00 -> 0.10  A couple of shirtless rappers are performing on a red stage.
     qvh_val__bm25 [1755] 1.00 -> 0.25  Two men cut up and spray paint a gym floor.
     qvh_val__bm25 [4982] 1.00 -> 0.25  Woman is reading a book.
     qvh_val__bm25 [7724] 0.33 -> 0.00  A woman in long brown hair is trying on a black hat in a sho
     qvh_val__bm25 [9554] 1.00 -> 0.25  Rapist being sentenced in court
     qvh_val__bm25 [4237] 1.00 -> 0.50  Display of different foods in Dubai
     qvh_val__bm25 [8671] 1.00 -> 0.20  Multiple kids with white tops are playing in back garden.
     qvh_val__bm25 [683] 0.50 -> 0.33  Woman picks up makeup from the floor.
     qvh_val__bm25 [344] 1.00 -> 0.00  People are doing tricks on surfboards.
     qvh_val__bm25 [3498] 0.50 -> 0.17  A lady checking out a pamphlet of a visitor attraction
     qvh_val__bm25 [10050] 0.00 -> 0.25  A cricket team with a red uniform is celebrating a win on th
     qvh_val__bm25 [9988] 1.00 -> 0.00  Man in pink top navigates a building in rubble.
     qvh_val__bm25 [7338] 1.00 -> 0.00  Security members wearing red vest stand in a row beside fans
     qvh_val__bm25 [3793] 0.50 -> 0.11  People many kids of foods in a airport.
     qvh_val__bm25 [1303] 0.50 -> 0.33  An Asian woman eating french fries and talking at the same t
     qvh_val__bm25 [7285] 1.00 -> 0.25  A man in white is browsing through clothes at a department s
     qvh_val__bm25 [8188] 1.00 -> 0.11  Kid walks around a backyard.
     qvh_val__bm25 [919] 1.00 -> 0.14  Baby is wrapped in the stroller inside.
     qvh_val__bm25 [1136] 0.50 -> 0.20  Two kids and a man walking and carrying suitcases through a 
     qvh_val__bm25 [6480] 0.20 -> 1.00  Two sisters fly to Fiji.
     qvh_val__bm25 [4540] 1.00 -> 0.50  A group of people are sailing on a boat.
     qvh_val__bm25 [2302] 0.50 -> 0.33  A view of beach surrounded by mountains in Cape Town
     qvh_val__bm25 [4157] 0.50 -> 1.00  Teacher and student writing on a electronic whiteboard
     qvh_val__bm25 [401] 1.00 -> 0.14  A man in a blue baseball cap is sitting while his son hangs 
     qvh_val__bm25 [4509] 0.50 -> 1.00  A woman is petting her very fluffy cat who looks to be sleep
     qvh_val__bm25 [1070] 1.00 -> 0.00  People are riding on motorcycles.
     qvh_val__bm25 [5826] 0.50 -> 0.20  Man goes shopping for cigars.
     qvh_val__bm25 [6518] 1.00 -> 0.14  A woman is sitting in front of a window wearing a very brigh
     qvh_val__bm25 [4378] 1.00 -> 0.00  A dash cam view of the car drive at night.
     qvh_val__bm25 [7671] 1.00 -> 0.20  People are hanging out at the beach.
     qvh_val__bm25 [2887] 1.00 -> 0.20  Bearded man in blue top narrates outside a apartment buildin
     qvh_val__bm25 [4477] 0.33 -> 1.00  The vlogger gives a tour of their hotel room.
     qvh_val__bm25 [4927] 0.20 -> 0.14  People are filing out of a bus at night.
     qvh_val__bm25 [939] 1.00 -> 0.25  Masked man walks around a city.
     qvh_val__bm25 [4287] 1.00 -> 0.14  Indian woman inside a car with her seat belt on, talking to 
     qvh_val__bm25 [5406] 0.50 -> 0.00  Friends receive their food from the waiter and eat it during
     qvh_val__bm25 [10053] 0.50 -> 0.10  Some African people walk together in a large group and atten
     qvh_val__bm25 [10066] 1.00 -> 0.17  An explosion sends a cloud of dust and smoke into the air in
     qvh_val__bm25 [525] 1.00 -> 0.10  Two men are looking at tools in Home Depot.
     qvh_val__bm25 [6939] 1.00 -> 0.00  Blonde man eats shirtless next to his friend.
     qvh_val__bm25 [1018] 1.00 -> 0.12  Blonde woman travels in a canoe.
     qvh_val__bm25 [2323] 0.20 -> 0.00  A girl's day routine on a Saturday
     qvh_val__bm25 [3525] 1.00 -> 0.33  A girl doing a selfie video in her night dress
     qvh_val__bm25 [1390] 1.00 -> 0.25  Display of cups and cakes on a store shelf
     qvh_val__bm25 [7990] 0.50 -> 0.10  A view from the window as the plane accelerates and takes of
     qvh_val__bm25 [2741] 0.50 -> 1.00  White American Vlogger showing her studio setup
  qvh_val__oracle_segment [5775] 0.50 -> 1.00  Woman in pink sari drinks a cocktail.
  qvh_val__oracle_segment [3370] 0.50 -> 1.00  Two people check out a bakery and eat some of the treats the
  qvh_val__oracle_segment [1950] 0.25 -> 1.00  A couple amazed by the view of the room they checked in
  qvh_val__oracle_segment [5690] 0.50 -> 1.00  The screen gives their social media handles.
  qvh_val__oracle_segment [9056] 0.00 -> 1.00  Woman holds a beer stein and drinks it.
  qvh_val__oracle_segment [8420] 0.50 -> 1.00  Footage of two eggs being fried on a small pan
  qvh_val__oracle_segment [5450] 0.00 -> 1.00  Man is talking on the same spot of a busy sidewalk.
  qvh_val__oracle_segment [3088] 0.25 -> 1.00  Teen girl does skincare routing on the plane.
  qvh_val__oracle_segment [7309] 0.33 -> 1.00  A man sets his drone on the ground and prepares to fly it.
  qvh_val__oracle_segment [6992] 0.33 -> 1.00  Woman uses hair spray in her hair then brushes it.
  qvh_val__oracle_segment [4370] 0.50 -> 1.00  Girls sharing some beautiful scenes during the drive
  qvh_val__oracle_segment [7724] 0.33 -> 1.00  A woman in long brown hair is trying on a black hat in a sho
  qvh_val__oracle_segment [683] 0.50 -> 1.00  Woman picks up makeup from the floor.
  qvh_val__oracle_segment [3498] 0.50 -> 1.00  A lady checking out a pamphlet of a visitor attraction
  qvh_val__oracle_segment [10050] 0.00 -> 1.00  A cricket team with a red uniform is celebrating a win on th
  qvh_val__oracle_segment [3793] 0.50 -> 1.00  People many kids of foods in a airport.
  qvh_val__oracle_segment [1303] 0.50 -> 1.00  An Asian woman eating french fries and talking at the same t
  qvh_val__oracle_segment [1136] 0.50 -> 1.00  Two kids and a man walking and carrying suitcases through a 
  qvh_val__oracle_segment [6480] 0.20 -> 1.00  Two sisters fly to Fiji.
  qvh_val__oracle_segment [2302] 0.50 -> 1.00  A view of beach surrounded by mountains in Cape Town
  qvh_val__oracle_segment [4157] 0.50 -> 1.00  Teacher and student writing on a electronic whiteboard
  qvh_val__oracle_segment [967] 0.00 -> 1.00  People walk through beautiful man made enviroments.
  qvh_val__oracle_segment [4509] 0.50 -> 1.00  A woman is petting her very fluffy cat who looks to be sleep
  qvh_val__oracle_segment [5826] 0.50 -> 1.00  Man goes shopping for cigars.
  qvh_val__oracle_segment [4477] 0.33 -> 1.00  The vlogger gives a tour of their hotel room.
  qvh_val__oracle_segment [4927] 0.20 -> 1.00  People are filing out of a bus at night.
  qvh_val__oracle_segment [8135] 0.25 -> 1.00  Woman carries a baby while walking.
  qvh_val__oracle_segment [5406] 0.50 -> 1.00  Friends receive their food from the waiter and eat it during
  qvh_val__oracle_segment [10053] 0.50 -> 1.00  Some African people walk together in a large group and atten
  qvh_val__oracle_segment [2323] 0.20 -> 1.00  A girl's day routine on a Saturday
  qvh_val__oracle_segment [1046] 0.50 -> 1.00  Man in black leans on a chair.
  qvh_val__oracle_segment [7990] 0.50 -> 1.00  A view from the window as the plane accelerates and takes of
  qvh_val__oracle_segment [2741] 0.50 -> 1.00  White American Vlogger showing her studio setup
   qvh_val__random [8294] 1.00 -> 0.50  a woman shows the camera an enamel pin
   qvh_val__random [10022] 1.00 -> 0.52  Black people wearing green outfits are speaking at a press c
   qvh_val__random [6656] 1.00 -> 0.48  A young woman  in a green jacket films her outfits on the mi
   qvh_val__random [6288] 1.00 -> 0.72  A black man in a red sweater is sprawling around in bed.
   qvh_val__random [1970] 1.00 -> 0.64  A group of young people check into their AirBnB... and love 
   qvh_val__random [5238] 1.00 -> 0.63  An woman in a black mask is shopping in a department store w
   qvh_val__random [1586] 1.00 -> 0.58  A girl doing her face make up
   qvh_val__random [7066] 1.00 -> 0.47  Vlogger walks past the desert counter.
   qvh_val__random [6472] 1.00 -> 0.59  Underwater views of whale sharks and people swimming with th
   qvh_val__random [9545] 1.00 -> 0.42  A group of men is walking in a deserted path.
   qvh_val__random [5775] 0.50 -> 0.43  Woman in pink sari drinks a cocktail.
   qvh_val__random [9842] 1.00 -> 0.47  Two men are walking next to a river.
   qvh_val__random [1271] 1.00 -> 0.64  A boy and girl interact with a clown in a mall.
   qvh_val__random [3888] 1.00 -> 0.53  YouTube subscribe button is in the bottom left.
   qvh_val__random [3370] 0.50 -> 0.51  Two people check out a bakery and eat some of the treats the
   qvh_val__random [10240] 1.00 -> 0.96  Mike Pence speaks in front of a blue background with words o
   qvh_val__random [5468] 1.00 -> 0.48  Names of countries are displayed on a wall.
   qvh_val__random [5923] 1.00 -> 0.40  A man is dipping his feet into the water of a river with fis
   qvh_val__random [4041] 1.00 -> 0.67  A man in a red tank top is smoking from a bong.
   qvh_val__random [9942] 1.00 -> 0.47  The Honorable Jackie Speier is speaking at some sort of conf
   qvh_val__random [3472] 1.00 -> 0.85  A woman in a stripped top and a cap is talking on different 
   qvh_val__random [4112] 1.00 -> 0.58  Vlogger gives a tour of the bathroom.
   qvh_val__random [1950] 0.25 -> 0.54  A couple amazed by the view of the room they checked in
   qvh_val__random [5690] 0.50 -> 0.18  The screen gives their social media handles.
   qvh_val__random [6046] 1.00 -> 0.94  Horse's head seen walking down the trail.
   qvh_val__random [9056] 0.00 -> 0.29  Woman holds a beer stein and drinks it.
   qvh_val__random [8987] 1.00 -> 0.52  women show the Bollywood walk of fame
   qvh_val__random [8173] 1.00 -> 0.42  Friends hug each other on the bed.
   qvh_val__random [7581] 1.00 -> 0.73  People sit behind a desk during a press conference.
   qvh_val__random [8420] 0.50 -> 0.55  Footage of two eggs being fried on a small pan
   qvh_val__random [8824] 1.00 -> 0.62  A couple are talking and showing the food and drink they had
   qvh_val__random [8309] 1.00 -> 0.95  A woman in a black blouse and a man in a pink t-shirt are ta
   qvh_val__random [3696] 1.00 -> 0.51  A young man standing in front of a whiteboard teaching a cla
   qvh_val__random [5450] 0.00 -> 0.51  Man is talking on the same spot of a busy sidewalk.
   qvh_val__random [8255] 1.00 -> 0.59  A young girl with glasses and a hat is recording herself whi
   qvh_val__random [3403] 1.00 -> 0.68  Couples having fun and sharing some cool scenes
   qvh_val__random [9590] 1.00 -> 0.33  A animation is showing sacks of money dropping down alongsid
   qvh_val__random [2583] 1.00 -> 0.49  Mother showing some peaches to her son and having chat
   qvh_val__random [4240] 1.00 -> 0.64  The dashboard of the car when it's driving.
   qvh_val__random [3088] 0.25 -> 0.40  Teen girl does skincare routing on the plane.
   qvh_val__random [7309] 0.33 -> 0.33  A man sets his drone on the ground and prepares to fly it.
   qvh_val__random [6316] 1.00 -> 0.47  A woman holding a camera and then putting it inside a backpa
   qvh_val__random [6084] 1.00 -> 0.54  Vlogger fills their car up with gas.
   qvh_val__random [2374] 1.00 -> 0.71  Woman talks to the camera from the tallest floor of a buildi
   qvh_val__random [657] 1.00 -> 0.59  Woman enters a hotel room and shows it off.
   qvh_val__random [7002] 1.00 -> 0.52  Man stands behind the woman at the table.
   qvh_val__random [2647] 1.00 -> 0.73  Blonde woman holds a makeup brush and palette and applies it
   qvh_val__random [3898] 1.00 -> 0.71  A lady cuddling her dogs at outdoors
   qvh_val__random [6992] 0.33 -> 0.42  Woman uses hair spray in her hair then brushes it.
   qvh_val__random [5209] 1.00 -> 0.86  Teams play in ping pong tournament.
   qvh_val__random [8327] 1.00 -> 0.58  Two table tennis players are playing an intense game with ea
   qvh_val__random [4370] 0.50 -> 0.63  Girls sharing some beautiful scenes during the drive
   qvh_val__random [536] 1.00 -> 0.45  A couple of shirtless rappers are performing on a red stage.
   qvh_val__random [1755] 1.00 -> 0.57  Two men cut up and spray paint a gym floor.
   qvh_val__random [5299] 1.00 -> 0.48  Vlogger sprinkles chocolate on rice cakes.
   qvh_val__random [4982] 1.00 -> 0.32  Woman is reading a book.
   qvh_val__random [582] 1.00 -> 0.43  vlogger is pointing to tea mugs.
   qvh_val__random [3739] 1.00 -> 0.52  Man with curly hair speaks directly to camera.
   qvh_val__random [7724] 0.33 -> 0.30  A woman in long brown hair is trying on a black hat in a sho
   qvh_val__random [9554] 1.00 -> 0.42  Rapist being sentenced in court
   qvh_val__random [4237] 1.00 -> 0.67  Display of different foods in Dubai
   qvh_val__random [8671] 1.00 -> 0.73  Multiple kids with white tops are playing in back garden.
   qvh_val__random [4973] 1.00 -> 0.29  A woman in white is holding up a black swewater with white s
   qvh_val__random [2469] 1.00 -> 0.69  Girl having some healthy breakfast
   qvh_val__random [5708] 1.00 -> 0.61  A man in a white shirt is holding up a silver laptop and rev
   qvh_val__random [683] 0.50 -> 0.42  Woman picks up makeup from the floor.
   qvh_val__random [344] 1.00 -> 0.52  People are doing tricks on surfboards.
   qvh_val__random [3498] 0.50 -> 0.58  A lady checking out a pamphlet of a visitor attraction
   qvh_val__random [10050] 0.00 -> 0.39  A cricket team with a red uniform is celebrating a win on th
   qvh_val__random [9988] 1.00 -> 0.45  Man in pink top navigates a building in rubble.
   qvh_val__random [7338] 1.00 -> 0.32  Security members wearing red vest stand in a row beside fans
   qvh_val__random [9690] 1.00 -> 0.68  Man in blue suit talks in front of a castle.
   qvh_val__random [5469] 1.00 -> 0.86  Man in white top sits on a park bench.
   qvh_val__random [3793] 0.50 -> 0.62  People many kids of foods in a airport.
   qvh_val__random [1303] 0.50 -> 0.64  An Asian woman eating french fries and talking at the same t
   qvh_val__random [7285] 1.00 -> 0.51  A man in white is browsing through clothes at a department s
   qvh_val__random [4648] 1.00 -> 0.65  Large group of people sit in fields.
   qvh_val__random [8188] 1.00 -> 0.46  Kid walks around a backyard.
   qvh_val__random [919] 1.00 -> 0.41  Baby is wrapped in the stroller inside.
   qvh_val__random [1136] 0.50 -> 0.62  Two kids and a man walking and carrying suitcases through a 
   qvh_val__random [9816] 1.00 -> 0.42  Man sits on a desk with a binder in front of time.
   qvh_val__random [6480] 0.20 -> 0.49  Two sisters fly to Fiji.
   qvh_val__random [4540] 1.00 -> 0.79  A group of people are sailing on a boat.
   qvh_val__random [2302] 0.50 -> 0.43  A view of beach surrounded by mountains in Cape Town
   qvh_val__random [4157] 0.50 -> 0.61  Teacher and student writing on a electronic whiteboard
   qvh_val__random [401] 1.00 -> 0.50  A man in a blue baseball cap is sitting while his son hangs 
   qvh_val__random [2355] 1.00 -> 0.43  A panel is talking in a auditorium.
   qvh_val__random [6950] 1.00 -> 0.53  A young woman reading in bed finally finishes the book "Atom
   qvh_val__random [9073] 1.00 -> 0.40  Woman holds up a book lying in bed.
   qvh_val__random [967] 0.00 -> 0.40  People walk through beautiful man made enviroments.
   qvh_val__random [4509] 0.50 -> 0.43  A woman is petting her very fluffy cat who looks to be sleep
   qvh_val__random [1070] 1.00 -> 0.49  People are riding on motorcycles.
   qvh_val__random [5826] 0.50 -> 0.47  Man goes shopping for cigars.
   qvh_val__random [2435] 1.00 -> 0.41  Man is wearing a yellow blanket around himself.
   qvh_val__random [6518] 1.00 -> 0.48  A woman is sitting in front of a window wearing a very brigh
   qvh_val__random [4378] 1.00 -> 0.42  A dash cam view of the car drive at night.
   qvh_val__random [7671] 1.00 -> 0.41  People are hanging out at the beach.
   qvh_val__random [2887] 1.00 -> 0.76  Bearded man in blue top narrates outside a apartment buildin
   qvh_val__random [502] 1.00 -> 0.53  A man is talking about the Christmas
   qvh_val__random [6546] 1.00 -> 0.95  A man in black t-shirt is talking in front of the camera whi
   qvh_val__random [4477] 0.33 -> 0.55  The vlogger gives a tour of their hotel room.
   qvh_val__random [4927] 0.20 -> 0.40  People are filing out of a bus at night.
   qvh_val__random [8135] 0.25 -> 0.47  Woman carries a baby while walking.
   qvh_val__random [2232] 1.00 -> 0.95  Human nature to compare things
   qvh_val__random [939] 1.00 -> 0.89  Masked man walks around a city.
   qvh_val__random [4287] 1.00 -> 0.73  Indian woman inside a car with her seat belt on, talking to 
   qvh_val__random [5406] 0.50 -> 0.51  Friends receive their food from the waiter and eat it during
   qvh_val__random [10053] 0.50 -> 0.46  Some African people walk together in a large group and atten
   qvh_val__random [10066] 1.00 -> 0.43  An explosion sends a cloud of dust and smoke into the air in
   qvh_val__random [525] 1.00 -> 0.55  Two men are looking at tools in Home Depot.
   qvh_val__random [6939] 1.00 -> 0.40  Blonde man eats shirtless next to his friend.
   qvh_val__random [8872] 1.00 -> 0.34  Two boys are eating and talking
   qvh_val__random [1018] 1.00 -> 0.53  Blonde woman travels in a canoe.
   qvh_val__random [1616] 1.00 -> 0.39  A man holding a little snake on his hand
   qvh_val__random [3530] 1.00 -> 0.90  A girl doing her face make up
   qvh_val__random [2323] 0.20 -> 0.35  A girl's day routine on a Saturday
   qvh_val__random [3525] 1.00 -> 0.78  A girl doing a selfie video in her night dress
   qvh_val__random [1390] 1.00 -> 0.47  Display of cups and cakes on a store shelf
   qvh_val__random [3035] 1.00 -> 0.72  Masked man drives while his friend wears a mask under his ch
   qvh_val__random [1046] 0.50 -> 0.44  Man in black leans on a chair.
   qvh_val__random [7990] 0.50 -> 0.49  A view from the window as the plane accelerates and takes of
   qvh_val__random [2741] 0.50 -> 0.80  White American Vlogger showing her studio setup
   qvh_val__random [10150] 1.00 -> 0.51  Black and white photo of a man indicating we are listening t
  qvh_val__whole_clip [5775] 0.50 -> 1.00  Woman in pink sari drinks a cocktail.
  qvh_val__whole_clip [3370] 0.50 -> 1.00  Two people check out a bakery and eat some of the treats the
  qvh_val__whole_clip [1950] 0.25 -> 1.00  A couple amazed by the view of the room they checked in
  qvh_val__whole_clip [5690] 0.50 -> 1.00  The screen gives their social media handles.
  qvh_val__whole_clip [9056] 0.00 -> 1.00  Woman holds a beer stein and drinks it.
  qvh_val__whole_clip [8420] 0.50 -> 1.00  Footage of two eggs being fried on a small pan
  qvh_val__whole_clip [5450] 0.00 -> 1.00  Man is talking on the same spot of a busy sidewalk.
  qvh_val__whole_clip [3088] 0.25 -> 1.00  Teen girl does skincare routing on the plane.
  qvh_val__whole_clip [7309] 0.33 -> 1.00  A man sets his drone on the ground and prepares to fly it.
  qvh_val__whole_clip [6992] 0.33 -> 1.00  Woman uses hair spray in her hair then brushes it.
  qvh_val__whole_clip [4370] 0.50 -> 1.00  Girls sharing some beautiful scenes during the drive
  qvh_val__whole_clip [7724] 0.33 -> 1.00  A woman in long brown hair is trying on a black hat in a sho
  qvh_val__whole_clip [683] 0.50 -> 1.00  Woman picks up makeup from the floor.
  qvh_val__whole_clip [3498] 0.50 -> 1.00  A lady checking out a pamphlet of a visitor attraction
  qvh_val__whole_clip [10050] 0.00 -> 1.00  A cricket team with a red uniform is celebrating a win on th
  qvh_val__whole_clip [3793] 0.50 -> 1.00  People many kids of foods in a airport.
  qvh_val__whole_clip [1303] 0.50 -> 1.00  An Asian woman eating french fries and talking at the same t
  qvh_val__whole_clip [1136] 0.50 -> 1.00  Two kids and a man walking and carrying suitcases through a 
  qvh_val__whole_clip [6480] 0.20 -> 1.00  Two sisters fly to Fiji.
  qvh_val__whole_clip [2302] 0.50 -> 1.00  A view of beach surrounded by mountains in Cape Town
  qvh_val__whole_clip [4157] 0.50 -> 1.00  Teacher and student writing on a electronic whiteboard
  qvh_val__whole_clip [967] 0.00 -> 1.00  People walk through beautiful man made enviroments.
  qvh_val__whole_clip [4509] 0.50 -> 1.00  A woman is petting her very fluffy cat who looks to be sleep
  qvh_val__whole_clip [5826] 0.50 -> 1.00  Man goes shopping for cigars.
  qvh_val__whole_clip [4477] 0.33 -> 1.00  The vlogger gives a tour of their hotel room.
  qvh_val__whole_clip [4927] 0.20 -> 1.00  People are filing out of a bus at night.
  qvh_val__whole_clip [8135] 0.25 -> 1.00  Woman carries a baby while walking.
  qvh_val__whole_clip [5406] 0.50 -> 1.00  Friends receive their food from the waiter and eat it during
  qvh_val__whole_clip [10053] 0.50 -> 1.00  Some African people walk together in a large group and atten
  qvh_val__whole_clip [2323] 0.20 -> 1.00  A girl's day routine on a Saturday
  qvh_val__whole_clip [1046] 0.50 -> 1.00  Man in black leans on a chair.
  qvh_val__whole_clip [7990] 0.50 -> 1.00  A view from the window as the plane accelerates and takes of
  qvh_val__whole_clip [2741] 0.50 -> 1.00  White American Vlogger showing her studio setup
