"""Check the first library hit for selected demo queries. No media or signed URLs are printed."""

import argparse

from seed_demo import VIDEOS, request

# A point inside each scene or utterance, independent of predicted boundaries.
CASES = [
    ("a lunar crater", "apollo.mp4", 35, "dense", ""),
    ("three parachutes in the sky", "apollo.mp4", 45, "dense", ""),
    (
        "organize and measure the best of our energies and skills",
        "apollo.mp4",
        13,
        "lexical",
        "energies and skills",
    ),
    ("slide titled B+ Tree Leaf Nodes", "indexing.mp4", 30, "ocr", "leaf nodes"),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    api = parser.parse_args().url.rstrip("/") + "/api"
    library = request(f"{api}/videos")
    ready = sorted(v["title"] for v in library if v["status"] == "ready")
    if ready != sorted(VIDEOS.values()) or len(library) != len(VIDEOS):
        raise SystemExit("Expected only the three ready demo videos. Use a separate demo library.")
    failed = False
    for query, filename, point, lane, phrase in CASES:
        result = request(f"{api}/search", "POST", {"q": query, "limit": 20})
        if not result["hits"]:
            print(f"FAIL  {query} returned no hits")
            failed = True
            continue
        hit = result["hits"][0]
        start, end = hit["start_s"], hit["end_s"]
        title = hit["video"]["title"]
        candidates = result["lane_sizes"].get(lane, 0)
        evidence = hit["ocr_text"] if lane == "ocr" else hit["text"]
        ok = (
            title == VIDEOS[filename]
            and start <= point < end
            and candidates > 0
            and phrase in evidence.lower()
            and (lane != "dense" or "span" in hit["signals"])
        )
        failed |= not ok
        print(f"{'PASS' if ok else 'FAIL'}  {query} → {title} [{start:g}, {end:g}) s · {lane}={candidates}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
