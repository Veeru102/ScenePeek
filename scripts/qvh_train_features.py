"""Per-second SigLIP features for QVHighlights train clips (Phase 2 training data; dense-only).

Same frames as the indexing pipeline (1 fps, 480 px wide, SigLIP image tower), without ASR/OCR.
Clips are grouped by source YouTube video (3.2 train clips per source on average): each source is
downloaded once, video-only at <= 480p (as the indexing pipeline fetches) with yt-dlp's chunked downloader, each
clip's frames are cut locally with accurate seeking, and the source is deleted. (Per-clip section
downloads stream through ffmpeg, which YouTube throttles to about real time.)

Output, resumable:
    data/features/qvh_train/<clip>.npy     float16 (n_seconds, 768), row i = second i of the clip
    data/features/qvh_train/_status.jsonl  one line per attempted clip (ok / unavailable / error)

Clips already in the library (eval/subsets/qvh_train_250.txt) are skipped; their features come
from dense_frames. Sample: source videos shuffled with a fixed seed, all of a source's remaining
train clips taken, until N clips.

    backend/.venv/bin/python scripts/qvh_train_features.py [N]
"""

import json
import random
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import numpy as np
from PIL import Image
from scenepeek.datasets.qvhighlights import (
    _UNAVAILABLE_MARKERS,
    QVHighlights,
    _ytdlp,
    parse_vid,
)
from scenepeek.ml import siglip
from scenepeek.pipeline import media

# 480p: the indexing pipeline's resolution. A 240p source gives frame embeddings with cosine ~0.91
# to the library's (0.99 at 480p) and trained worse models (eval/results/phase2/local_domain_dev.json);
# those features are kept in data/features/qvh_train (240p, superseded).
OUT = ROOT / "data/features/qvh_train_480"
ANN = ROOT / "data/qvhighlights"
FORMAT = "bv*[height<=480][ext=mp4]/bv*[height<=480]/b[height<=480]"


def download(yt: str, dest: Path) -> str | None:
    """None on success, else 'unavailable' or 'error: ...'."""
    cmd = [_ytdlp(), "--quiet", "--no-warnings", "--no-playlist", "--socket-timeout", "30",
           "--retries", "3", "--match-filter", "duration < 3600", "-f", FORMAT, "-o", str(dest),
           f"https://www.youtube.com/watch?v={yt}"]  # fmt: skip
    try:
        p = subprocess.run(
            cmd, capture_output=True, text=True, timeout=900, check=False
        )
    except subprocess.TimeoutExpired:
        return "error: timeout"
    if p.returncode == 0 and dest.exists():
        return None
    err = (p.stderr or p.stdout or "")[-300:]
    if p.returncode == 0:  # filtered out by --match-filter
        return "unavailable"
    return (
        "unavailable"
        if any(m in err.lower() for m in _UNAVAILABLE_MARKERS)
        else f"error: {err}"
    )


def main(n: int) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    clips = [v.external_id for v in QVHighlights().iter_videos(ANN, "train")]
    indexed = set((ROOT / "eval/subsets/qvh_train_250.txt").read_text().split())
    by_src: dict[str, list[str]] = {}
    for c in sorted(set(clips) - indexed):
        by_src.setdefault(parse_vid(c)[0], []).append(c)
    sources = sorted(by_src)
    random.Random("scenepeek-qvh-train-features").shuffle(sources)
    chosen, total = [], 0
    for s in sources:
        if total >= n:
            break
        chosen.append(s)
        total += len(by_src[s])
    status_f = OUT / "_status.jsonl"
    final = ("ok", "unavailable")  # other errors (bot checks, timeouts) are retried
    done = (
        {r["clip"] for r in map(json.loads, status_f.open()) if r["status"] in final}
        if status_f.exists()
        else set()
    )
    todo = [s for s in chosen if any(c not in done for c in by_src[s])]
    print(
        f"{len(todo)} sources to fetch ({total} clips sampled, {len(done)} clips done)",
        flush=True,
    )
    lock = threading.Lock()
    work = Path(tempfile.mkdtemp(prefix="qvhfeat_"))

    def log(row: dict) -> None:
        with lock, status_f.open("a") as f:
            f.write(json.dumps(row) + "\n")

    def fetch(src: str):
        d = work / src
        d.mkdir(parents=True, exist_ok=True)
        return src, d, download(src, d / "v.mp4")

    def bounded(pool, items, ahead=12):
        """pool.map with at most `ahead` downloads in flight or waiting (bounds temp disk)."""
        futs, it = [], iter(items)
        for x in it:
            futs.append(pool.submit(fetch, x))
            if len(futs) >= ahead:
                break
        while futs:
            yield futs.pop(0).result()
            nxt = next(it, None)
            if nxt is not None:
                futs.append(pool.submit(fetch, nxt))

    ok = 0
    with ThreadPoolExecutor(4) as pool:
        for i, (src, d, err) in enumerate(bounded(pool, todo), 1):
            try:
                for clip in by_src[src]:
                    if clip in done:
                        continue
                    if err:
                        log(
                            {
                                "clip": clip,
                                "status": err.split(":")[0],
                                "detail": err[:200],
                            }
                        )
                        continue
                    _, start, end = parse_vid(clip)
                    try:
                        paths = media.sample_frames(
                            d / "v.mp4", d / "frames", start, end, 1.0, 480
                        )
                        ims = [Image.open(p) for p in paths]
                        vecs = siglip.embed_images(ims)
                        for im in ims:
                            im.close()
                        vecs = np.asarray(vecs, dtype=np.float16)[: int(end - start)]
                        if len(vecs) < 0.9 * (
                            end - start
                        ):  # source shorter than the clip claims
                            log(
                                {
                                    "clip": clip,
                                    "status": "error",
                                    "detail": f"only {len(vecs)} frames",
                                }
                            )
                            continue
                        np.save(OUT / f"{clip}.npy", vecs)
                        log({"clip": clip, "status": "ok", "n": len(vecs)})
                        ok += 1
                    except Exception as e:  # noqa: BLE001
                        log({"clip": clip, "status": "error", "detail": str(e)[-200:]})
            finally:
                shutil.rmtree(d, ignore_errors=True)
            if i % 25 == 0:
                print(f"{i}/{len(todo)} sources, {ok} clips ok", flush=True)
    shutil.rmtree(work, ignore_errors=True)
    print(f"done: {ok} new clips", flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2750)
