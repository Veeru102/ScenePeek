# Scene Reel

[Watch the silent reel](../docs/screenshots/scene-reel.webp) · [Eruption still](../docs/screenshots/scene-reel-lava.jpg) · [Launch still](../docs/screenshots/scene-reel-launch.jpg)

Five source videos, one unscoped search per scene. The searches were chosen after inspecting actual results on the completed local index.

| Clip | Exact query | First returned span | Reviewed frame |
|---|---|---:|---:|
| Kīlauea Lava Fountains | a column of red lava against the black crater wall | 0:11–0:23 | 0:16 |
| Artemis I at Liftoff | a rocket lifts off at night in a cloud of fire and smoke | 0:30–0:37 | 0:33 |
| Flapjack Octopus | an orange creature spreads like an umbrella on the seafloor | 0:50–0:53 | 0:52 |
| Canadarm2 Captures Dragon | a white robotic arm reaches for a spacecraft against black space | 0:49–2:07 | 0:55 |
| Washington, D.C. in Motion | bright arches of water with buildings lit behind them | 0:54–1:04 | 0:58 |

The animation starts playback at the returned start time for each result. All five top results contain the manually reviewed frame. The robotic arm is visible over a longer sequence, which yields a broad interval. These are curated examples. SigLIP scores individual frames against the description. The verifier checks that the span includes a visually relevant frame and leaves motion, event ordering and boundary accuracy unscored. [Recorded API results](scene-reel-results.jsonl)

The five neutral API titles are *Scene Reel 01–05*. Friendly names are applied at display time. The stored sources contain no audio for this reel. Each request produced 51 candidates in both visual lanes and zero transcript, lexical or OCR candidates. The UI plots the real per-second similarities and shades the estimated interval. The [Field Notes comparison](field-notes.md) is a separate demo library, and the [historical evaluation](../docs/benchmarks.md#retrieval-and-localization) uses a separate corpus.

## Run it

Start the [local stack](../README.md#run-locally) with an empty library. The checks ran with a native Apple Silicon API and worker, PostgreSQL 14.18 with pgvector 0.8.1, and Moto as the local S3 test server.

```sh
python3 scripts/seed_field_notes.py --manifest demo/scene-reel.json
python3 scripts/check_scene_reel.py
```

The seeder downloads the source transcodes to a temporary cache, checks their SHA-256 values and prepares the clips with FFmpeg. The [manifest](scene-reel.json) pins the sources and exact trims. Both commands accept `--url`. The verifier queries the running API and checks rank one, the reviewed frame, and the presence of real visual scores.

## Footage credits

The reel is a silent screen recording of ScenePeek with editorial captions and shortened waits. The five source excerpts were trimmed from Wikimedia Commons 480p transcodes, converted to H.264, and had their audio removed. Timestamps in the app are relative to the excerpts. The recording and screenshot edits are shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The original footage retains the rights shown below.

| Source | Credit and source rights | Source interval |
|---|---|---:|
| [Kīlauea Episode 18 Lava Fountaining](https://commons.wikimedia.org/wiki/File:April_22%2C_2025_%E2%80%94_K%C4%ABlauea_Episode_18_Lava_Fountaining_Video.webm) | USGS, video by H. Winslow and M. Patrick, US public domain. [Original release](https://www.usgs.gov/media/videos/april-22-2025-kilauea-episode-18-lava-fountaining-video) | 0:03–0:52 |
| [Artemis I Launches to the Moon](https://commons.wikimedia.org/wiki/File:NASA%E2%80%99s_Artemis_I_mission_lifted_off_on_Nov_16%2C_2022_from_Kennedy_Space_Center%E2%80%99s_Launch_Complex_39B_%28Artemis_I_Launches_to_the_Moon_%28Official_NASA_Recap%29%29.webm) | NASA Headquarters, US public-domain video. [NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/) | 0:29–1:45 |
| [Flapjack octopus on the seafloor](https://commons.wikimedia.org/wiki/File:Flapjack_octopus_seafloor.webm) | NOAA Ocean Exploration, US public domain. [NOAA media information](https://oceanexplorer.noaa.gov/about/media-kit/) | 0:08–1:22 |
| [SpaceX CRS-13 Dragon capture](https://commons.wikimedia.org/wiki/File:SpaceX_CRS-13_Dragon_capture%2C_17_December_2017.webm) | NASA TV, US public-domain video | 1:40–4:35 |
| [DC In Motion](https://commons.wikimedia.org/wiki/File:DC_In_Motion_1.webm) | Tellurian Media, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) | 0:13–2:33 |
