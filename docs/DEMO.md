# Search and recovery walkthrough

See the [Scene Reel](../demo/scene-reel.md) for the current visual demo and [Field Notes](../demo/field-notes.md) for the transcript-only comparison.

The [78-second recording](release-walkthrough.mp4) shows the earlier interface. It combines a local search session, saved load-test results and PostgreSQL recovery test output. The recording is silent. The lecture transcript came from a narrated version. Use the NASA montage for speech search with the bundled library.

| Time | Demonstration | Current equivalent |
|---|---|---|
| 0:00–0:08 | Search across transcripts, screen text and frames | Search for **slide titled B+ Tree Leaf Nodes** |
| 0:08–0:25 | Seek to the estimated interval and inspect evidence | Play past the slide change near 0:24 and open the timestamp |
| 0:25–0:41 | Inspect candidate counts, inference wait and localization | Open **Engineering** and expand the retrieval trace |
| 0:41–0:59 | Compare successful p95 and rejected requests at 15 requests/s | [Load test results](benchmarks.md#concurrent-search-and-overload-behavior) |
| 0:59–1:12 | Recover a lease and reject a stale transcript pointer | [Worker recovery](ingestion.md#recovery-tests) |
| 1:12–1:18 | Replay the examples locally | [Setup](../README.md#run-locally) and [overload exercise](operations.md#run-a-local-load-comparison) |
