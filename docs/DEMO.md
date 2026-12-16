# ScenePeek in 78 seconds

The [captioned walkthrough](release-walkthrough.mp4) uses screenshots from the local development demo, saved benchmark measurements, and the output of the two PostgreSQL-backed recovery tests. It is a silent cut. The screenshots show the original local transcript example. Use the OCR query in the public seed collection or substitute a recording you can share for a live speech demonstration. For a live presentation, use the same sequence with the seeded library and the Engineering panel already available.

| Time | Show | Say |
|---|---|---|
| 0:00–0:08 | Search screen and the B+ tree query | “ScenePeek searches video by transcript, on-screen text, and frame similarity.” |
| 0:08–0:25 | Select the result at 0:24, play briefly, then open its timestamp | “Candidate retrieval finds the video. Per-second similarity localizes a span inside it. The result shows the nearby transcript and OCR alongside playback.” |
| 0:25–0:41 | Open Engineering and point to candidate counts, encode wait, and localization | “This is the request trace. You can see how much each lane returned and distinguish time waiting for inference from time running it.” |
| 0:41–0:59 | Show the fixed-arrival comparison and highlight both latency and rejections | “At 15 offered requests per second, admission control reduced successful p95 to 0.62–0.66 seconds. Goodput stayed near 10–11 per second, with 27 of 120 requests rejected.” |
| 0:59–1:12 | Show the recovery tests and identify the attempt that commits | “A late worker can finish an upload after losing its lease. The replacement attempt owns the database pointer, so the late upload can't replace the published transcript.” |
| 1:12–1:18 | End on the two commands and report | “The repository includes the demo collection, the recovery replay, and the full benchmark conditions.” |

For live demos, run `make seed-demo`, `make demo-overload`, and `make demo-recovery` beforehand. Keep the two Phase 6 arrival-rate runs available as a reference. The small demo library has different latency and capacity than the benchmark corpus.

## Discussion prompts

- **Search.** Explain why candidate retrieval and time localization have separate budgets. The HNSW sweep measures frame overlap versus exact search. A serving decision also needs ranked video and moment quality.
- **AI infrastructure.** Explain which part of encoding was waiting and which was compute. Use the batch-size experiment to show where a larger accelerator batch stopped paying off.
- **Backend.** Explain where admission is enforced, what work a rejected request avoids, and why successful p95 and rejection rate belong together.
- **Databases and distributed systems.** Walk through the attempt-scoped object PUT, fenced pointer commit, and retry after a crash on either side of that commit. Discuss index selectivity and why the reaper skips a currently locked lease.
