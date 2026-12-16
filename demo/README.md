# Check the demo library

Use [the native setup](../README.md#run-locally) with a separate empty library. Run `make seed-demo` and wait for all three videos to finish. The seeder reuses titles, so an older file with the same title can change results. Run `python3 scripts/check_demo.py` against the local API or add `--url http://localhost:8000` to specify the server.

These are selected **qualitative examples** from one fresh index with default search settings. The API and worker ran natively on Apple Silicon with PostgreSQL 14.18, pgvector 0.8.1 and a Moto S3 test server. The scenes are still photographs with hard cuts. The queries were selected after inspecting results. They do not estimate accuracy on unseen videos.

| Library query | First result | What to verify |
|---|---|---|
| a lunar crater | Moonshot, 0:30–0:40 | The crater fills the frame. Speech has ended. |
| three parachutes in the sky | Moonshot, 0:40–0:50 | The same video now shows the capsule descending. No spoken or printed cue names the parachutes. |
| organize and measure the best of our energies and skills | Moonshot, 0:10–0:29 | Play the recording and compare the highlighted transcript. The phrase starts around 0:11. |
| slide titled B+ Tree Leaf Nodes | Storage and Indexing, 0:23–0:48 | Play past the cut near 0:24. Compare the slide with the OCR output. |

The check requires the expected video at rank one, a span containing a chosen reference second and a nonempty candidate lane. It also checks the nearby words for speech and OCR, or a span score for the visual examples. Lane counts apply to the whole query. They cannot isolate one signal's contribution to rank. The script does not assess full event boundaries. For example, the speech result includes the next sentence.

![Parachute result at 40 seconds, NASA imagery](../docs/screenshots/visual.jpg)

![Speech search highlighting the matching phrase, NASA imagery](../docs/screenshots/release-search.jpg)

Open **Engineering** to inspect encoder wait, compute time and candidates. **Why this match** shows the raw scores available for each result. Select **Open video** for a filmstrip, timestamped transcript and search within that video. **Copy timestamp** links to the start on the current instance. Recipients need access to that same instance and library.

![Video page with timestamped transcript, NASA imagery](../docs/screenshots/release-video.jpg)

## Sources and edits

The two silent database lectures are original project slides rendered from the [lecture source](../scripts/synth/lectures.yaml). Each contains one video stream with no narration, subtitles or chapter metadata. The [load generator queries](queries.json) exercise the API and include wording from earlier lectures. The 50-second `media/apollo.mp4` montage, screenshots and [animated demo](../docs/screenshots/scenepeek.gif) use the following NASA material for an informational search demonstration, under [NASA’s media usage guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/). The source pages credit NASA or identify mission photographs and list no separate third-party restriction for these selections. NASA does not endorse this project. The repository's MIT license does not grant rights to NASA media, marks or likenesses.

| Interval | NASA source |
|---|---|
| 0:00–0:10 | [Apollo 13 launch](https://www.nasa.gov/image-article/apollo-13-launch/), image feature 305 |
| 0:10–0:30 | [Mission Control, S70-35141](https://www.nasa.gov/history/apollo-13-crew-returns-safely-to-earth/) |
| 0:30–0:40 | [Tsiolkovsky crater, AS13-60-8637](https://www.nasa.gov/history/houston-weve-had-a-problem/) |
| 0:40–0:50 | [Command module under parachutes, S70-35652](https://www.nasa.gov/history/apollo-13-crew-returns-safely-to-earth/) |
| Audio from 0:01 to about 0:28 | John F. Kennedy, [We Choose the Moon](https://www.nasa.gov/wp-content/uploads/2015/01/586447main_JFKwechoosemoonspeech.mp3), via [NASA Historical Sounds](https://www.nasa.gov/historical-sounds/) |

The GIF shows the running application with editorial captions, shortened waits and silent playback. Its timing is illustrative. The 1962 speech accompanies 1970 photographs as an editorial pairing. It is separate from Apollo 13 mission audio. FFmpeg scaled and padded the four photographs to 960×540, encoded the sequence as H.264 at 12 fps and added the speech as AAC with silence before and after. SHA-256 of the bundled montage is `dac4442113daf311938b436c59b023b27978a08a7bb2e257c014b7454aada498`.
