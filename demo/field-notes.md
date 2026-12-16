# Field Notes

Seven real-world clips set apart frames of interest from footage that shares objects, colors or setting. The timelapse has multiple night scenes and water features. The train excerpt has several angles on the locomotive as well as passengers and spectators. The original audio is preserved where present, including speech in the Apollo archive. Titles and upload filenames are neutral.

Start the [local stack](../README.md#run-locally) with an empty library. Run `python3 scripts/seed_field_notes.py` and then `python3 scripts/check_field_notes.py`. Both scripts accept `--url`. The seeder downloads approximately 350 MB from Wikimedia Commons, verifies published-input checksums and caches the prepared clips locally. The [manifest](field-notes.json) records the exact source, author, license, checksum, start offset and duration of each excerpt.

## Observed comparison

| Query | Multimodal rank one | Reference second | Transcript-only rank one |
|---|---|---:|---|
| streams of headlights curve alongside dark water | 02, 2:04–2:14 | 129 | 07, 0:00–0:10 |
| bright arches of water with buildings lit behind them | 02, 0:54–1:04 | 58 | 04, 0:00–0:10 |
| a plume of white steam covers the wheels as people stand by the tracks | 01, 1:18–1:31 | 84 | 07, 0:00–0:10 |
| a close-up of rippled orange skin with a raised eye | 03, 1:06–1:20 | 70 | 07, 0:00–0:10 |

The reported video and reference second matched the top multimodal span on all four examples. The transcript-only baseline uses BGE transcript embeddings and PostgreSQL full-text search followed by segment ranking. It keeps both text lanes and disables visual candidates, OCR and the visual localizer. On this set it missed all four reference moments at rank one. The multimodal requests had zero OCR and lexical candidates in these examples. The baseline had six transcript embedding candidates. Neither configuration searches titles or filenames.

[Recorded API comparison](field-notes-results.jsonl). The queries were selected after inspecting real results. They illustrate visual evidence and temporal localization on this library. The reference seconds verify scene placement and do not score full action boundaries. SigLIP compares individual frames to the query. A clip can depict the requested action without the model verifying its motion or event order. Native Apple Silicon API and worker, PostgreSQL 14.18, pgvector 0.8.1 and a local Moto S3 test server were used. Playback in the animation has editorial captions and shortened pauses.

The relevance timeline plots actual cosine similarities within the selected video, with a relative vertical scale. Longer videos retain the highest-scoring sample in each bin for display. The shaded interval comes from the serving localizer, which smooths the scores and expands around peaks. Click the curve or use the keyboard slider to seek. The server does no extra embedding or index pass to draw the curve.

[Field Notes comparison recording](../docs/screenshots/field-notes.webp) · [Headlight match](../docs/screenshots/field-notes-lights.jpg) · [Fountain match](../docs/screenshots/field-notes-fountain.jpg) · [Steam match and relevance timeline](../docs/screenshots/field-notes-steam.jpg) · [Transcript-only result](../docs/screenshots/field-notes-baseline.jpg)

## Reading the result order

The app uses display aliases such as *Steam at Vatican Station*. The stored API titles remain *Field Notes 01–07*, and the uploader uses neutral filenames. The demo checker verifies results by those neutral API titles.

The result rail puts rank one first and keeps all returned results in order. Current scores are relative within a search. In the seven-clip library, both the headlight query and an absent scene (*a penguin types on a laptop in a grocery store*) produced a top score of 1.0. The latter ranked the Apollo clip first. The UI therefore shows “Top result” and the actual visual trace where available. The scores in Engineering are useful for debugging, and the demo does not use them as confidence thresholds.

## Footage credits

The demo uses Wikimedia Commons' 480p transcodes. The downloaded originals remain local. FFmpeg trims the indicated excerpts and encodes them in H.264/AAC. Times in the demo are relative to the excerpts. The screen recording is a silent edit of the actual application. The footage-derived imagery in the recording and screenshots is shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), with the underlying sources credited below. The project code remains MIT.

| ID | Source and creator | Source license | Source interval |
|---|---|---|---|
| 01 | [Steam locomotive at Vatican Railway station](https://commons.wikimedia.org/wiki/File:2015-09-11-steam-locomotive-FS-625-017-at-Vatican-Railway-station.webm), Giuseppe Cocco | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) | 1:10–3:40 |
| 02 | [DC In Motion](https://commons.wikimedia.org/wiki/File:DC_In_Motion_1.webm), Tellurian Media | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) | 0:13–2:33 |
| 03 | [Flapjack octopus on the seafloor](https://commons.wikimedia.org/wiki/File:Flapjack_octopus_seafloor.webm), NOAA Ocean Exploration | US public domain | Full clip |
| 04 | [Flowing lava at Kīlauea](https://commons.wikimedia.org/wiki/File:Flowing_Lava_at_Kilauea%2C_Hawaii.webm), Christoph Strässler | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) | Full clip |
| 05 | [Shove it](https://commons.wikimedia.org/wiki/File:Shove_it.webm), TheContreOfficial | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) | Full clip |
| 06 | [African elephant at a watering hole](https://commons.wikimedia.org/wiki/File:African_Elephant_Movie_2019-07-28.webm), Axel Tschentscher | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Full clip |
| 07 | [Apollo 13 Splashdown and Recovery](https://commons.wikimedia.org/wiki/File:Apollo_13_Splashdown_and_Recovery_%28KSC-19700417-MH-NAS01-0001-Apollo_13_Splashdown_and_Recovery_B_1373%29.webm), NASA Kennedy Space Center | US public domain | 49:40–52:45 |
