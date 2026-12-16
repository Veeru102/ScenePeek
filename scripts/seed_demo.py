"""Upload the bundled demo videos to a running ScenePeek instance."""

import argparse
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
VIDEOS = {
    "apollo.mp4": "Moonshot · Kennedy and Apollo 13 (NASA)",
    "indexing.mp4": "ScenePeek Demo · Storage and Indexing",
    "replication.mp4": "ScenePeek Demo · Consensus and Replication",
}


def request(url, method="GET", payload=None, content_type="application/json"):
    data = json.dumps(payload).encode() if isinstance(payload, dict) else payload
    with urlopen(
        Request(url, data=data, method=method, headers={"Content-Type": content_type}),
        timeout=60,
    ) as res:
        body = res.read()
        return (
            json.loads(body)
            if res.headers.get_content_type() == "application/json"
            else None
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument(
        "--wait",
        type=int,
        default=300,
        help="Seconds to wait for indexing. Zero enqueues only.",
    )
    args = parser.parse_args()
    videos = f"{args.url.rstrip('/')}/api/videos"
    existing = {
        v["title"]: v
        for v in request(videos)
        if v["status"] in ("uploaded", "processing", "ready")
    }
    pending = {}
    for filename, title in VIDEOS.items():
        if title in existing:
            video_id = existing[title]["id"]
        else:
            path = ROOT / "demo" / "media" / filename
            upload = request(
                videos,
                "POST",
                {
                    "filename": filename,
                    "title": title,
                    "size_bytes": path.stat().st_size,
                },
            )
            request(upload["upload_url"], "PUT", path.read_bytes(), "video/mp4")
            video_id = upload["video_id"]
            request(f"{videos}/{video_id}/complete", "POST")
        pending[video_id] = title
        print(f"{title} [{video_id}]", flush=True)

    if not args.wait:
        return
    deadline = time.monotonic() + args.wait
    while pending and time.monotonic() < deadline:
        for video_id, title in list(pending.items()):
            status = request(f"{videos}/{video_id}")
            if status["status"] == "failed" or status["chunks_failed"]:
                raise SystemExit(
                    f"{title} failed to index. Check the System page and worker logs."
                )
            if status["status"] == "ready":
                print(f"Ready: {title}", flush=True)
                del pending[video_id]
        if pending:
            time.sleep(2)
    if pending:
        raise SystemExit(
            "Indexing is still in progress. Confirm a worker is running, then rerun this command."
        )


if __name__ == "__main__":
    main()
