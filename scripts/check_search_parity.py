"""Compare sequential rankings between API revisions against the same database snapshot."""

import argparse
import json
import random
from pathlib import Path

import httpx
from benchmark_search_load import REPORT


def signature(report):
    return [
        (h["segment_id"], h["start_s"], h["end_s"], h["score"]) for h in report["hits"]
    ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = random.Random(6).sample(json.loads(REPORT.read_text())["queries"], 24)
    matches = []
    with httpx.Client(timeout=120) as client:
        for row in rows:
            results = [
                signature(
                    client.post(
                        f"{url}/api/search", json={"q": row["text"], "limit": 10}
                    )
                    .raise_for_status()
                    .json()
                )
                for url in (args.before, args.after)
            ]
            matches.append({"qid": row["id"], "identical": results[0] == results[1]})
    args.output.write_text(
        json.dumps(
            {"identical": sum(r["identical"] for r in matches), "queries": matches},
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
