"""Label-assisted OCR diagnostic on the two natural positive title windows."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from scenepeek.ml.ocr import lines_to_text, ocr_image
from scenepeek.pipeline.media import sample_frames
from scenepeek.search.phrase_evidence import contains_phrase, phrase_tokens

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    spec = json.loads((ROOT / "eval/benchmarks/phase5_natural.json").read_text())
    rows = []
    for row in spec["queries"]:
        if row["kind"] != "positive" or row["first_source"] != "ocr":
            continue
        source = args.directory / (row["video"] + "-evaluation.mp4")
        start, end = row["first_window"]
        tokens = phrase_tokens(row["first"])
        for width in (640, 1280):
            with TemporaryDirectory() as temporary:
                started = perf_counter()
                paths = sample_frames(source, Path(temporary), start, end, 1, width)
                observations = [lines_to_text(ocr_image(str(path))) for path in paths]
            rows.append(
                {
                    "id": row["id"],
                    "width": width,
                    "frames": len(observations),
                    "matches": sum(
                        contains_phrase(text, tokens) for text in observations
                    ),
                    "elapsed_ms": (perf_counter() - started) * 1000,
                }
            )
    args.output.write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    main()
