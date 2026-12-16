"""Download, verify and index a real-world demo collection."""

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from urllib.request import Request, urlopen

from seed_demo import request, seed

MANIFEST = Path(__file__).resolve().parents[1] / "demo" / "field-notes.json"


def prepare(clip, directory):
    target = directory / clip["filename"]
    if target.exists():
        return
    source = target.with_suffix(".webm")
    temp = target.with_suffix(".part.mp4")
    try:
        print(f"Preparing {clip['title']} from {clip['author']}", flush=True)
        req = Request(
            clip["download"], headers={"User-Agent": "ScenePeekDemo/1.0 (github.com/Veeru102/ScenePeek)"}
        )
        with urlopen(req, timeout=120) as response, source.open("wb") as output:
            shutil.copyfileobj(response, output)
        with source.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != clip["sha256"]:
                raise SystemExit(
                    f"Source checksum changed. Review {clip['source']} before updating the manifest."
                )
        length = ["-t", str(clip["duration_s"])] if clip["duration_s"] is not None else []
        audio = ["-an"] if clip.get("strip_audio") else ["-c:a", "aac"]
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-ss",
                str(clip["start_s"]),
                "-i",
                str(source),
                *length,
                "-vf",
                "scale=trunc(iw/2)*2:trunc(ih/2)*2",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                str(clip["crf"]),
                *audio,
                "-movflags",
                "+faststart",
                str(temp),
            ],
            check=True,
        )
        temp.replace(target)
    finally:
        source.unlink(missing_ok=True)
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--media-dir", type=Path)
    parser.add_argument("--wait", type=int, default=600)
    args = parser.parse_args()
    clips = json.loads(args.manifest.read_text())
    media_dir = args.media_dir or Path.home() / ".cache/scenepeek" / args.manifest.stem
    existing = request(f"{args.url.rstrip('/')}/api/videos")
    titles = {clip["title"] for clip in clips}
    if any(video["title"] not in titles for video in existing):
        raise SystemExit("Use a separate demo library for this collection.")
    media_dir.mkdir(parents=True, exist_ok=True)
    uploaded = {
        video["title"] for video in existing if video["status"] in ("uploaded", "processing", "ready")
    }
    for clip in clips:
        if clip["title"] not in uploaded:
            prepare(clip, media_dir)
    seed(args.url, args.wait, media_dir, {c["filename"]: c["title"] for c in clips})


if __name__ == "__main__":
    main()
