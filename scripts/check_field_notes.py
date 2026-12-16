"""Compare actual visual localization with transcript-only retrieval on Field Notes."""

import argparse
import json

from seed_demo import request
from seed_field_notes import MANIFEST

# Reference seconds chosen by inspecting the actual frames in each excerpt.
CASES = [
    ("streams of headlights curve alongside dark water", "02", 129),
    ("bright arches of water with buildings lit behind them", "02", 58),
    ("a plume of white steam covers the wheels as people stand by the tracks", "01", 84),
    ("a close-up of rippled orange skin with a raised eye", "03", 70),
]


def contains(hit, title, second):
    return hit["video"]["title"] == title and hit["start_s"] <= second < hit["end_s"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", default="http://localhost:8000")
    api = p.parse_args().url.rstrip("/") + "/api"
    expected = sorted(c["title"] for c in json.loads(MANIFEST.read_text()))
    videos = request(f"{api}/videos")
    if (
        len(videos) != len(expected)
        or sorted(v["title"] for v in videos if v["status"] == "ready") != expected
    ):
        raise SystemExit("Expected exactly the seven ready Field Notes clips.")
    failed = False
    for q, number, second in CASES:
        first = {}
        title = f"Field Notes {number}"
        for mode in ("multimodal", "transcript"):
            r = request(f"{api}/search", "POST", {"q": q, "mode": mode, "include_visual_trace": True})
            hits = r["hits"]
            first[mode] = bool(hits and contains(hits[0], title, second))
            if mode == "multimodal":
                failed |= not hits or not r["visual_traces"].get(hits[0]["video"]["id"])
            else:
                failed |= bool(r["lane_sizes"].keys() - {"text", "lexical"} or r["visual_traces"])
            top = hits[0] if hits else None
            print(
                json.dumps(
                    {
                        "query": q,
                        "mode": mode,
                        "reference": [title, second],
                        "reference_in_top1": first[mode],
                        "top1": [top["video"]["title"], top["start_s"], top["end_s"]] if top else None,
                        "candidate_counts": r["lane_sizes"],
                    }
                )
            )
        failed |= not first["multimodal"] or first["transcript"]
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
