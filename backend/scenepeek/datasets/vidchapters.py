"""Chapter grounding: uploader-written YouTube chapter titles as queries over lectures and
tutorials, ground truth the chapter's span. Built by scripts/build_chapters_benchmark.py into
eval/benchmarks/chapters/{train,dev,test}.jsonl (QVHighlights-shaped rows); whole videos are
fetched with yt-dlp on demand and indexed by the normal pipeline (ASR and OCR included)."""

from collections.abc import Iterable
from pathlib import Path

from scenepeek.datasets.base import QuerySpec, VideoSpec
from scenepeek.datasets.qvhighlights import QVHighlights, _ytdlp, run_ytdlp


class VidChapters(QVHighlights):
    name = "chapters"
    version = "vidchapters-ids-2023/chapters-2026-12-08"
    splits = ("train", "dev", "test")
    files = {s: f"{s}.jsonl" for s in splits}

    def _rows(self, root: Path, split: str) -> Iterable[dict]:
        import json

        path = root / self.files[split]
        if not path.exists():
            raise FileNotFoundError(f"{path} not found: run scripts/build_chapters_benchmark.py build")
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
            yield VideoSpec(
                external_id=r["vid"],
                split=split,
                duration_s=float(r["duration"]),
                source_url=f"https://www.youtube.com/watch?v={r['vid']}",
                meta={
                    "youtube_id": r["vid"],
                    "channel_id": r.get("channel_id"),
                    "category": r.get("category"),
                },
            )

    def iter_queries(self, root: Path, split: str) -> Iterable[QuerySpec]:
        for r in self._rows(root, split):
            yield QuerySpec(
                external_id=r["qid"],
                video_external_id=r["vid"],
                split=split,
                text=r["query"],
                relevant=[(float(a), float(b)) for a, b in r["relevant_windows"]],
                meta={"duration": r.get("duration")},
            )

    def fetch(self, video: VideoSpec, dest: Path, max_height: int = 480) -> None:
        ytdlp = _ytdlp()
        if ytdlp is None:
            raise RuntimeError("yt-dlp is not installed (uv sync --extra bench)")
        h = max_height
        fmt = f"bv*[height<={h}][ext=mp4]+ba[ext=m4a]/b[height<={h}][ext=mp4]/b[height<={h}]"
        cmd = [ytdlp, "--quiet", "--no-warnings", "--no-playlist", "--socket-timeout", "30", "--retries", "3",
               "-f", fmt, "--merge-output-format", "mp4", "-o", str(dest), video.source_url]  # fmt: skip
        run_ytdlp(cmd, dest, video.external_id, timeout_s=1800)
