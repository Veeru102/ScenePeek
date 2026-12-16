"""Measure SigLIP image batch-size throughput and embedding parity on a local video."""

import argparse
import itertools
import json
import platform
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
import torch
from benchmark_search_load import distribution
from PIL import Image

from scenepeek.ml import siglip
from scenepeek.ml.registry import device
from scenepeek.pipeline.media import sample_frames


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    batches = (1, 4, 8, 16, 32)
    with TemporaryDirectory() as tmp:
        files = sample_frames(args.video, Path(tmp), 0, 60, 1, 480)
        images = []
        for path in files:
            with Image.open(path) as image:
                images.append(image.convert("RGB"))

    direct = siglip.embed_images(images, batch_size=16)
    runs = {batch: [] for batch in batches}
    deviations = {batch: [] for batch in batches}
    for batch in itertools.chain(batches, reversed(batches), batches):
        start = perf_counter()
        result = siglip.embed_images(images, batch_size=batch)
        runs[batch].append((perf_counter() - start) * 1000)
        deviations[batch].append(float(np.max(np.abs(result - direct))))
    args.output.write_text(
        json.dumps(
            {
                "platform": platform.platform(),
                "device": device(),
                "torch": torch.__version__,
                "frames": len(images),
                "video_name": args.video.name,
                "batch": {
                    batch: {
                        "ms": distribution(times),
                        "samples_ms": times,
                        "median_frames_per_s": len(images) * 1000 / sorted(times)[1],
                        "max_abs_diff_vs_16": max(deviations[batch]),
                    }
                    for batch, times in runs.items()
                },
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
