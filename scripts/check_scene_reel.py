"""Verify Scene Reel queries against the five indexed clips and return observed rank-one hits."""

import argparse
import json
from pathlib import Path

from seed_demo import request

ROOT = Path(__file__).resolve().parents[1] / "demo"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    api = parser.parse_args().url.rstrip("/") + "/api"
    videos = request(f"{api}/videos")
    titles = sorted(clip["title"] for clip in json.loads((ROOT / "scene-reel.json").read_text()))
    if len(videos) != len(titles) or sorted(v["title"] for v in videos if v["status"] == "ready") != titles:
        raise SystemExit("Expected exactly the five ready Scene Reel videos.")

    failed = False
    for case in json.loads((ROOT / "scene-reel-queries.json").read_text()):
        query = case["query"]
        result = request(f"{api}/search", "POST", {"q": query, "include_visual_trace": True})
        hit = next(iter(result["hits"]), None)
        title = hit["video"]["title"] if hit else None
        span = [hit["start_s"], hit["end_s"]] if hit else None
        counts = result["lane_sizes"]
        has_trace = bool(hit and result["visual_traces"].get(hit["video"]["id"]))
        ok = (
            title == case["video"]
            and span is not None
            and span[0] <= case["reference_s"] < span[1]
            and has_trace
            and counts.get("visual", 0) > 0
            and all(counts.get(lane, 0) == 0 for lane in ("text", "ocr", "lexical"))
        )
        failed |= not ok
        print(
            json.dumps(
                {
                    "query": query,
                    "reference": [case["video"], case["reference_s"]],
                    "top1": [title, *span] if span else None,
                    "reference_in_top1": ok,
                    "candidate_counts": counts,
                    "visual_trace": has_trace,
                }
            )
        )
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
