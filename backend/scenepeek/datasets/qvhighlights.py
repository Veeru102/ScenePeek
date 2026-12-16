"""QVHighlights (Lei et al., 2021): 150 s YouTube clips with free-form queries and 2 s-granular
moment windows. Annotations are the `highlight_{train,val}_release.jsonl` files from the
moment_detr release, placed under `--dir`; videos are fetched with yt-dlp on demand."""

import json
import os
import shutil
import signal
import subprocess
from collections.abc import Iterable
from pathlib import Path

from scenepeek.datasets.base import QuerySpec, Unavailable, VideoSpec

FILES = {"train": "highlight_train_release.jsonl", "val": "highlight_val_release.jsonl"}
_UNAVAILABLE_MARKERS = ("unavailable", "private video", "has been removed", "not available", "no longer")


def parse_vid(vid: str) -> tuple[str, float, float]:
    """'NUsG9BgSes0_210.0_360.0' -> ('NUsG9BgSes0', 210.0, 360.0). YouTube ids may contain '_'."""
    yt, start, end = vid.rsplit("_", 2)
    return yt, float(start), float(end)


def _ytdlp() -> str | None:
    """yt-dlp from PATH, else the one installed next to this interpreter (a venv that is not
    activated: workers started as .venv/bin/python never see .venv/bin on PATH)."""
    import sys

    found = shutil.which("yt-dlp")
    if found:
        return found
    local = Path(sys.executable).parent / "yt-dlp"
    return str(local) if local.exists() else None


class QVHighlights:
    name = "qvhighlights"
    version = "release-2021"
    splits = tuple(FILES)

    def _rows(self, root: Path, split: str) -> Iterable[dict]:
        path = root / FILES[split]
        if not path.exists():
            raise FileNotFoundError(
                f"{path} not found — download the moment_detr annotation release into {root}"
            )
        with path.open() as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)

    def iter_videos(self, root: Path, split: str) -> Iterable[VideoSpec]:
        seen: set[str] = set()
        for r in self._rows(root, split):
            if r["vid"] in seen:
                continue
            seen.add(r["vid"])
            yt, start, end = parse_vid(r["vid"])
            yield VideoSpec(
                external_id=r["vid"],
                split=split,
                duration_s=float(r.get("duration") or (end - start)),
                source_url=f"https://www.youtube.com/watch?v={yt}",
                meta={"youtube_id": yt, "clip_start_s": start, "clip_end_s": end},
            )

    def iter_queries(self, root: Path, split: str) -> Iterable[QuerySpec]:
        for r in self._rows(root, split):
            yield QuerySpec(
                external_id=str(r["qid"]),
                video_external_id=r["vid"],
                split=split,
                text=r["query"],
                relevant=[(float(a), float(b)) for a, b in r["relevant_windows"]],
                meta={"saliency_scores": r.get("saliency_scores"), "duration": r.get("duration")},
            )

    def fetch(self, video: VideoSpec, dest: Path, max_height: int = 480) -> None:
        ytdlp = _ytdlp()
        if ytdlp is None:
            raise RuntimeError("yt-dlp is not installed (uv sync --extra bench)")
        start, end = video.meta["clip_start_s"], video.meta["clip_end_s"]
        cmd = [
            ytdlp,
            "--quiet",
            "--no-warnings",
            "--no-playlist",
            "--socket-timeout",
            "30",
            "--retries",
            "3",
            "-f",
            f"bv*[height<={max_height}][ext=mp4]+ba[ext=m4a]/b[height<={max_height}][ext=mp4]/b[height<={max_height}]",
            "--download-sections",
            f"*{start:.0f}-{end:.0f}",
            "--force-keyframes-at-cuts",
            "--merge-output-format",
            "mp4",
            "-o",
            str(dest),
            video.source_url,
        ]
        run_ytdlp(cmd, dest, video.external_id, timeout_s=600)


def run_ytdlp(cmd: list[str], dest: Path, label: str, timeout_s: int) -> None:
    """Run yt-dlp in its own process group. A stalled ffmpeg child would otherwise hang the worker
    forever, because a plain timeout kills yt-dlp but not the ffmpeg it spawned."""
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True
    )
    try:
        out, err = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        dest.unlink(missing_ok=True)
        raise RuntimeError(f"yt-dlp stalled for {timeout_s // 60} minutes on {label}") from None
    if proc.returncode != 0 or not dest.exists():
        err = (err or out)[-2000:]
        if any(m in err.lower() for m in _UNAVAILABLE_MARKERS):
            raise Unavailable(err)
        raise RuntimeError(f"yt-dlp failed: {err}")
