"""Sample bounded OCR windows around indexed observations for a shortlisted video."""

import subprocess
from dataclasses import dataclass, replace
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory

from scenepeek.core import storage
from scenepeek.ml.ocr import lines_to_text, ocr_image
from scenepeek.search.phrase_evidence import contains_phrase, phrase_tokens
from scenepeek.search.service import Observation, ResultHit

WINDOW_S = 12
SAMPLE_STEP_S = 1


@dataclass
class RefinementStats:
    windows: int = 0
    frames: int = 0
    failed_windows: int = 0


def _sample(anchor: ResultHit, output: Path) -> list[Path]:
    url = storage.internal_client().generate_presigned_url(
        "get_object", Params={"Bucket": storage.bucket(), "Key": anchor.video.web_key}, ExpiresIn=120
    )
    window = WINDOW_S
    if anchor.video.duration_s is not None:
        window = min(window, anchor.video.duration_s - anchor.start_s)
    if window <= 0:
        return []
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-threads",
            "1",
            "-rw_timeout",
            "4000000",
            "-ss",
            str(anchor.start_s),
            "-i",
            url,
            "-t",
            str(window),
            "-an",
            "-filter_threads",
            "1",
            "-vf",
            "fps=1:start_time=0,scale='min(640,iw)':-2",
            "-frames:v",
            str(WINDOW_S),
            "-threads",
            "1",
            str(output / "%03d.jpg"),
        ],
        check=True,
        capture_output=True,
        timeout=10,
    )
    return sorted(output.glob("*.jpg"))


def supported_runs(samples: list[tuple[float, bool]]) -> list[tuple[float, ...]]:
    """A nonmatching sample or a gap breaks a run. The final timestamp is a point observation."""
    runs: list[list[float]] = []
    previous = None
    for timestamp, matched in samples:
        if matched:
            if previous is None or not isclose(timestamp - previous, SAMPLE_STEP_S, abs_tol=1e-6):
                runs.append([])
            runs[-1].append(timestamp)
            previous = timestamp
        else:
            previous = None
    return [tuple(run) for run in runs]


def refine_ocr(anchor: ResultHit, phrase: str, stats: RefinementStats) -> list[ResultHit]:
    stats.windows += 1
    tokens = phrase_tokens(phrase)
    try:
        with TemporaryDirectory(prefix="scenepeek-ocr-") as directory:
            frames = _sample(anchor, Path(directory))
            samples = []
            for index, frame in enumerate(frames):
                stats.frames += 1
                matched = contains_phrase(lines_to_text(ocr_image(str(frame))), tokens)
                samples.append((anchor.start_s + index * SAMPLE_STEP_S, matched))
    except (OSError, subprocess.SubprocessError):
        stats.failed_windows += 1
        return []
    refined = []
    for points in supported_runs(samples):
        if len(points) < 2:
            continue
        end = points[-1]
        refined.append(
            replace(
                anchor,
                start_s=points[0],
                end_s=end,
                observation=Observation("ocr_resampled", points[0], end, points),
            )
        )
    return refined


def shortlist_ocr(
    hits: list[ResultHit], opposite: list[ResultHit], max_gap_s: float, *, first: bool
) -> ResultHit | None:
    """Choose one anchor with a plausible same-video counterpart after bounded sampling."""
    for hit in hits:
        if not hit.video.web_key:
            continue
        for other in opposite:
            if hit.video.id != other.video.id:
                continue
            gap = other.start_s - hit.end_s if first else hit.start_s - other.end_s
            max_anchor_gap = max_gap_s + WINDOW_S if first else max_gap_s
            if 0 <= gap <= max_anchor_gap:
                return hit
    return None
