! confirm_train_corpus_dense_v10 vs confirm_train_corpus_new_default: confirm_train_corpus_dense_v10 ran from a dirty tree (diff 7d4bedc82bc6bedd)
! confirm_train_corpus_dense_v10 vs confirm_train_corpus_new_default: confirm_train_corpus_new_default ran from a dirty tree (diff 7d4bedc82bc6bedd)
! confirm_train_corpus_dense_v10 vs confirm_train_corpus_segment: confirm_train_corpus_dense_v10 ran from a dirty tree (diff 7d4bedc82bc6bedd)
! confirm_train_corpus_dense_v10 vs confirm_train_corpus_segment: confirm_train_corpus_segment ran from a dirty tree (diff 7d4bedc82bc6bedd)

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| confirm_train_corpus_dense_v10 | 0.484 | 0.292 | 0.227 | 0.440 | 0.315 | 0.199 | 0.310 | 0.505 | 0.606 | 0.480 | 346 |
| confirm_train_corpus_new_default | 0.513 | 0.333 | 0.259 | 0.472 | 0.350 | 0.223 | 0.347 | 0.526 | 0.608 | 0.504 | 172 |
| confirm_train_corpus_segment | 0.535 | 0.065 | 0.018 | 0.139 | 0.060 | 0.018 | 0.313 | 0.558 | 0.637 | 0.509 | 313 |

Paired bootstrap vs confirm_train_corpus_dense_v10 (10k resamples; Holm-Bonferroni over all 8 deltas below, * = adjusted p < 0.05):
  confirm_train_corpus_new_default  Δmrr +0.029  [95% CI -0.003, +0.061]  p=0.0756 p_holm=0.1512  n=216
  confirm_train_corpus_new_default  Δrecall@5 +0.021  [95% CI -0.014, +0.057]  p=0.2528 p_holm=0.2528  n=216
  confirm_train_corpus_new_default  Δr1@0.5 +0.042  [95% CI +0.009, +0.079]  p=0.0200 p_holm=0.0800  n=216
  confirm_train_corpus_new_default  Δmap +0.024  [95% CI +0.006, +0.043]  p=0.0102 p_holm=0.0510  n=216
  confirm_train_corpus_segment  Δmrr +0.051  [95% CI +0.021, +0.080]  p=0.0008 p_holm=0.0048  n=216 *
  confirm_train_corpus_segment  Δrecall@5 +0.053  [95% CI +0.005, +0.103]  p=0.0312 p_holm=0.0936  n=216
  confirm_train_corpus_segment  Δr1@0.5 -0.227  [95% CI -0.287, -0.171]  p=0.0000 p_holm=0.0000  n=216 *
  confirm_train_corpus_segment  Δmap -0.181  [95% CI -0.220, -0.143]  p=0.0000 p_holm=0.0000  n=216 *

Per-group deltas below are exploratory: unadjusted 95% CIs, no significance claimed.

### all

| config | mrr | r1@0.5 | r1@0.7 | r5@0.5 | map@0.5 | map | recall@1 | recall@5 | recall@10 | ndcg@10 | latency_p50_ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| confirm_train_corpus_dense_v10 | 0.484 | 0.292 | 0.227 | 0.440 | 0.315 | 0.199 | 0.310 | 0.505 | 0.606 | 0.480 | 346 |
| confirm_train_corpus_new_default | 0.513 | 0.333 | 0.259 | 0.472 | 0.350 | 0.223 | 0.347 | 0.526 | 0.608 | 0.504 | 172 |
| confirm_train_corpus_segment | 0.535 | 0.065 | 0.018 | 0.139 | 0.060 | 0.018 | 0.313 | 0.558 | 0.637 | 0.509 | 313 |
  confirm_train_corpus_new_default  Δmrr +0.029  [95% CI -0.003, +0.061]  n=216
  confirm_train_corpus_segment  Δmrr +0.051  [95% CI +0.021, +0.080]  n=216

Per-query MRR changes vs confirm_train_corpus_dense_v10:
  confirm_train_corpus_new_default [4401] 1.00 -> 0.14  Woman works out at the gym.
  confirm_train_corpus_new_default [7928] 1.00 -> 0.25  A woman is recording the insides of an old restaurant in Cub
  confirm_train_corpus_new_default [186] 0.10 -> 0.25  Man is standing center of the frame in front of a glass wall
  confirm_train_corpus_new_default [4493] 0.25 -> 0.10  Shirtless man swims in a lagoon.
  confirm_train_corpus_new_default [1588] 0.25 -> 1.00  A man practicing baseball throwing
  confirm_train_corpus_new_default [5108] 0.14 -> 0.25  Man and woman have a conversation on the couch.
  confirm_train_corpus_new_default [2352] 0.00 -> 0.10  A video of a guy diving into water from a hill top
  confirm_train_corpus_new_default [6040] 0.14 -> 1.00  A young tourist couple enjoy delicious-looking korean food a
  confirm_train_corpus_new_default [792] 0.11 -> 0.17  Three masked young women share a song by a tall tree.
  confirm_train_corpus_new_default [9601] 1.00 -> 0.25  A man in a pink shirt is being escorted by police in handcuf
  confirm_train_corpus_new_default [2753] 0.10 -> 0.00  South Indian family having fun and enjoying with childrens
  confirm_train_corpus_new_default [2920] 0.00 -> 0.14  A couple sits in bed feeding one another chocolates.
  confirm_train_corpus_new_default [8863] 0.00 -> 0.14  A lady is dishing out the curry dish into the tray.
  confirm_train_corpus_new_default [1640] 0.14 -> 0.25  A guy playing with his two kids
  confirm_train_corpus_new_default [1328] 0.14 -> 0.25  Woman makes herself a nice bath.
  confirm_train_corpus_new_default [581] 0.25 -> 1.00  Man wears a black mask in the car.
  confirm_train_corpus_new_default [2452] 0.25 -> 1.00  Bearded man talks into his phone.
  confirm_train_corpus_new_default [7897] 0.25 -> 0.10  A woman is showing her view looks from the window.
  confirm_train_corpus_new_default [9921] 0.00 -> 0.14  People are assembling in flooded streets to help one another
  confirm_train_corpus_new_default [9324] 0.10 -> 0.00  Official explain measures taken after extreme weather condit
  confirm_train_corpus_new_default [3506] 0.10 -> 0.25  A woman crossing a narrow unstable bridge made out of ropes 
  confirm_train_corpus_new_default [5830] 0.25 -> 0.14  A couple are on the boat and are showing videos of the sea.
  confirm_train_corpus_new_default [2152] 0.17 -> 0.33  The patio area of a hotel is shown at sunset.
  confirm_train_corpus_new_default [9235] 1.00 -> 0.25  Reporters are showing the forest which a tragedy occured wit
  confirm_train_corpus_new_default [501] 0.14 -> 0.00  Chef cuts garlic on the cutting board.
  confirm_train_corpus_new_default [4165] 0.10 -> 0.14  Man sits next to a large circle light.
  confirm_train_corpus_new_default [10247] 0.25 -> 1.00  Soldiers are patrolling and pointing their guns in city stre
  confirm_train_corpus_new_default [4257] 0.25 -> 0.10  man sharing  footage of Qatar air port
  confirm_train_corpus_new_default [118] 1.00 -> 0.25  women sharing some laws for dog owners
  confirm_train_corpus_new_default [4443] 0.10 -> 0.25  Man walks around shirtless at the beach.
  confirm_train_corpus_new_default [827] 0.14 -> 0.25  People jump over sticks on the floor.
  confirm_train_corpus_new_default [3695] 0.25 -> 1.00  A woman preparing food in front a large red and yellow conta
  confirm_train_corpus_new_default [8665] 0.00 -> 0.10  A woman is sat in front of a mirror with a young girl and th
  confirm_train_corpus_new_default [5855] 0.10 -> 0.14  A monkey is chilling in a palm tree.
  confirm_train_corpus_new_default [4424] 0.14 -> 1.00  Visitors are browsing items for sale on display on a red clo
  confirm_train_corpus_new_default [4372] 1.00 -> 0.00  Girl in glasses she telling story how she and her friend Hin
  confirm_train_corpus_new_default [7225] 0.25 -> 1.00  A baby is jumping while being secured by a colorful protecti
  confirm_train_corpus_new_default [9024] 0.10 -> 1.00  a woman stands at the front of a boat
  confirm_train_corpus_new_default [1602] 0.14 -> 0.00  Crowd cheering in a football match
  confirm_train_corpus_new_default [7136] 0.12 -> 0.20  Woman clips a stack of paper together.
  confirm_train_corpus_new_default [956] 0.25 -> 1.00  Dog walks down a hill.
  confirm_train_corpus_new_default [2009] 0.00 -> 0.25  Three women are introducing two boxes of snack in a room.
  confirm_train_corpus_new_default [5444] 0.25 -> 1.00  A young asian woman waiting in line to get on a boat
  confirm_train_corpus_new_default [289] 0.25 -> 1.00  Chef slices up mushrooms on a cutting board.
  confirm_train_corpus_new_default [10158] 0.25 -> 1.00  Different dollar amounts are shown in slides.
  confirm_train_corpus_new_default [6539] 0.25 -> 0.10  A woman rides in a car on a scenic drive from South Goa to N
  confirm_train_corpus_segment [2666] 0.00 -> 0.10  Girl sharing reviews about some makeup techniques and makeup
  confirm_train_corpus_segment [2109] 0.25 -> 0.50  A lady eating Pizza margarita in a restaurant on her tour
  confirm_train_corpus_segment [4401] 1.00 -> 0.25  Woman works out at the gym.
  confirm_train_corpus_segment [5312] 0.00 -> 1.00  A girl in a gray t shirt is making coffee and adding a lot o
  confirm_train_corpus_segment [2744] 0.00 -> 0.14  A woman in white sweater is in the kitchen cooking.
  confirm_train_corpus_segment [899] 0.00 -> 1.00  A woman handles her pet hamster and shows off its cage.
  confirm_train_corpus_segment [6343] 0.25 -> 0.50  A man with glasses is VLOGging his trip.
  confirm_train_corpus_segment [5722] 0.00 -> 0.11  View of a plane in flight from the window.
  confirm_train_corpus_segment [186] 0.10 -> 0.25  Man is standing center of the frame in front of a glass wall
  confirm_train_corpus_segment [3677] 0.25 -> 0.50  Blonde man looks stressed driving a car.
  confirm_train_corpus_segment [8680] 1.00 -> 0.33  Searching for an apartment in La Brea
  confirm_train_corpus_segment [4493] 0.25 -> 0.33  Shirtless man swims in a lagoon.
  confirm_train_corpus_segment [1588] 0.25 -> 0.33  A man practicing baseball throwing
  confirm_train_corpus_segment [4611] 0.00 -> 0.20  Woman showing a historic museum fort
  confirm_train_corpus_segment [5108] 0.14 -> 0.33  Man and woman have a conversation on the couch.
  confirm_train_corpus_segment [2352] 0.00 -> 0.17  A video of a guy diving into water from a hill top
  confirm_train_corpus_segment [6619] 0.00 -> 0.20  A boy is talking about his bus travel  experiance
  confirm_train_corpus_segment [6040] 0.14 -> 0.33  A young tourist couple enjoy delicious-looking korean food a
  confirm_train_corpus_segment [792] 0.11 -> 0.00  Three masked young women share a song by a tall tree.
  confirm_train_corpus_segment [4749] 0.25 -> 0.50  Two kids sit together in the front of the boat.
  confirm_train_corpus_segment [7895] 0.50 -> 0.11  A shirtless guy has jumped on the water.
  confirm_train_corpus_segment [2753] 0.10 -> 0.25  South Indian family having fun and enjoying with childrens
  confirm_train_corpus_segment [9351] 1.00 -> 0.20  A fire chief is giving a press conference while referring to
  confirm_train_corpus_segment [2920] 0.00 -> 0.17  A couple sits in bed feeding one another chocolates.
  confirm_train_corpus_segment [8863] 0.00 -> 0.17  A lady is dishing out the curry dish into the tray.
  confirm_train_corpus_segment [308] 0.25 -> 0.50  Woman in black top is holding her coffee mug.
  confirm_train_corpus_segment [1640] 0.14 -> 0.25  A guy playing with his two kids
  confirm_train_corpus_segment [1299] 0.00 -> 0.12  Person with gray shirt and a blue backpack drives a motorcyc
  confirm_train_corpus_segment [10100] 0.00 -> 0.10  A picture of an official is shown before she gives a speech 
  confirm_train_corpus_segment [1328] 0.14 -> 0.33  Woman makes herself a nice bath.
  confirm_train_corpus_segment [5728] 0.25 -> 0.00  Woman in green top walks around in the wilderness.
  confirm_train_corpus_segment [581] 0.25 -> 0.50  Man wears a black mask in the car.
  confirm_train_corpus_segment [3621] 0.00 -> 0.14  Tourist showing his hotel room in Huston
  confirm_train_corpus_segment [4565] 0.33 -> 1.00  After ordering drinks at Starbucks, 2 girls prepare them wit
  confirm_train_corpus_segment [856] 0.10 -> 0.25  Bearded man walks around outside with a backpack.
  confirm_train_corpus_segment [2452] 0.25 -> 0.50  Bearded man talks into his phone.
  confirm_train_corpus_segment [2197] 0.00 -> 0.10  Girl getting emotional while leaving trip for tourist
  confirm_train_corpus_segment [7897] 0.25 -> 0.00  A woman is showing her view looks from the window.
  confirm_train_corpus_segment [4916] 0.14 -> 0.00  A woman applies face cream and talks to the camera.
  confirm_train_corpus_segment [9921] 0.00 -> 0.14  People are assembling in flooded streets to help one another
  confirm_train_corpus_segment [9324] 0.10 -> 0.25  Official explain measures taken after extreme weather condit
  confirm_train_corpus_segment [3206] 0.25 -> 0.50  A woman in shades walks forward slowly in a narrow ally whil
  confirm_train_corpus_segment [6290] 0.33 -> 1.00  some group of people in a cooking class mixing up some recip
  confirm_train_corpus_segment [3506] 0.10 -> 0.25  A woman crossing a narrow unstable bridge made out of ropes 
  confirm_train_corpus_segment [5830] 0.25 -> 0.50  A couple are on the boat and are showing videos of the sea.
  confirm_train_corpus_segment [2152] 0.17 -> 0.00  The patio area of a hotel is shown at sunset.
  confirm_train_corpus_segment [7716] 1.00 -> 0.33  Man walks away from a pink building.
  confirm_train_corpus_segment [1838] 0.00 -> 0.10  A girl explaining  about a religious statue in India
  confirm_train_corpus_segment [9224] 0.20 -> 0.33  Family sharing wildfire memories
  confirm_train_corpus_segment [501] 0.14 -> 0.33  Chef cuts garlic on the cutting board.
  confirm_train_corpus_segment [3152] 0.14 -> 0.33  A video blogger chatting with a local kid
  confirm_train_corpus_segment [6900] 0.00 -> 0.10  Woman washes the dishes in the sink.
  confirm_train_corpus_segment [4165] 0.10 -> 0.25  Man sits next to a large circle light.
  confirm_train_corpus_segment [6699] 0.00 -> 1.00  A woman describes another attraction in Brazil's in Cabo Fri
  confirm_train_corpus_segment [4343] 0.00 -> 0.14  Woman in flight attendant uniform vlogs from her parked car.
  confirm_train_corpus_segment [10247] 0.25 -> 0.20  Soldiers are patrolling and pointing their guns in city stre
  confirm_train_corpus_segment [4257] 0.25 -> 0.50  man sharing  footage of Qatar air port
  confirm_train_corpus_segment [2510] 0.00 -> 0.14  Ice cream is being made in different stores.
  confirm_train_corpus_segment [4443] 0.10 -> 0.25  Man walks around shirtless at the beach.
  confirm_train_corpus_segment [9883] 0.00 -> 0.11  Woman in pink sits with her face blurred out.
  confirm_train_corpus_segment [827] 0.14 -> 0.33  People jump over sticks on the floor.
  confirm_train_corpus_segment [9811] 0.14 -> 0.20  Blonde woman sits in a parked car.
  confirm_train_corpus_segment [3695] 0.25 -> 0.50  A woman preparing food in front a large red and yellow conta
  confirm_train_corpus_segment [8625] 0.00 -> 0.33  A woman brushes a horse.
  confirm_train_corpus_segment [8665] 0.00 -> 0.17  A woman is sat in front of a mirror with a young girl and th
  confirm_train_corpus_segment [5855] 0.10 -> 0.25  A monkey is chilling in a palm tree.
  confirm_train_corpus_segment [8689] 0.25 -> 0.50  A woman transfers onions from a cutting board to a pan and s
  confirm_train_corpus_segment [4424] 0.14 -> 0.33  Visitors are browsing items for sale on display on a red clo
  confirm_train_corpus_segment [1243] 0.00 -> 0.33  Young girl sharing Christmas day plan
  confirm_train_corpus_segment [4372] 1.00 -> 0.00  Girl in glasses she telling story how she and her friend Hin
  confirm_train_corpus_segment [7225] 0.25 -> 0.50  A baby is jumping while being secured by a colorful protecti
  confirm_train_corpus_segment [9024] 0.10 -> 0.25  a woman stands at the front of a boat
  confirm_train_corpus_segment [9902] 0.25 -> 0.50  Man asks Donald Trump a question then takes a photo with him
  confirm_train_corpus_segment [1307] 0.50 -> 1.00  Tourist girls enjoying  on hilltop
  confirm_train_corpus_segment [4059] 0.14 -> 0.20  A young woman sitting on her hotel bed and talking to the ca
  confirm_train_corpus_segment [1022] 0.25 -> 0.50  Man in red top eats a sandwich.
  confirm_train_corpus_segment [1602] 0.14 -> 0.33  Crowd cheering in a football match
  confirm_train_corpus_segment [8980] 0.50 -> 1.00  Man holds up his fingers like he's counting during a snowsto
  confirm_train_corpus_segment [7136] 0.12 -> 0.00  Woman clips a stack of paper together.
  confirm_train_corpus_segment [956] 0.25 -> 0.50  Dog walks down a hill.
  confirm_train_corpus_segment [4382] 0.14 -> 0.33  A couple are at a restaurant eating from checkered plates.
  confirm_train_corpus_segment [2009] 0.00 -> 0.20  Three women are introducing two boxes of snack in a room.
  confirm_train_corpus_segment [1148] 1.00 -> 0.50  Monkey is playing with a water bottle.
  confirm_train_corpus_segment [5444] 0.25 -> 0.33  A young asian woman waiting in line to get on a boat
  confirm_train_corpus_segment [289] 0.25 -> 0.50  Chef slices up mushrooms on a cutting board.
  confirm_train_corpus_segment [4722] 0.00 -> 0.12  Two men walk down the street together.
  confirm_train_corpus_segment [3106] 0.25 -> 0.50  Woman wears a fashionable blue cap while out about her day.
  confirm_train_corpus_segment [5793] 1.00 -> 0.50  Woman in blue jacket skis down a mountain.
  confirm_train_corpus_segment [10158] 0.25 -> 0.50  Different dollar amounts are shown in slides.
  confirm_train_corpus_segment [4241] 0.25 -> 0.50  Elephants drink water from a lake.
  confirm_train_corpus_segment [6539] 0.25 -> 0.00  A woman rides in a car on a scenic drive from South Goa to N
