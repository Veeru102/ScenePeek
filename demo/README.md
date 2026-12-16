# Demo collection

The two MP4s contain only the video tracks of slides rendered from the project's [lecture source](../scripts/synth/lectures.yaml). Audio, subtitles, container metadata, and chapter metadata were removed from the publication copies. FFprobe reports one video stream per clip. The slides contain project-authored text and rendered pixels. The repository contains no font files or system-voice recordings.

Start the API and a worker, then run `make seed-demo`. The helper reuses existing matching uploads. Try **slide titled B+ Tree Leaf Nodes**, or use the other [sample queries](queries.json) for the load demo. Upload your own recording to exercise speech retrieval.
