"""Upload a small local fixture and verify the live worker's committed ASR checkpoint."""

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path

import httpx
from phase4_sequence_benchmark import wait_ready
from sqlalchemy import create_engine, text

from scenepeek.core import storage
from scenepeek.core.config import get_settings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8019")
    args = parser.parse_args()
    with httpx.Client(base_url=args.url, timeout=120) as client:
        target = (
            client.post(
                "/api/videos",
                json={
                    "filename": args.video.name,
                    "title": "Phase 6 checkpoint smoke",
                },
            )
            .raise_for_status()
            .json()
        )
        video = target["video_id"]
        with args.video.open("rb") as media:
            checksum = hashlib.file_digest(media, "sha256").hexdigest()
            media.seek(0)
            client.put(
                target["upload_url"],
                content=media,
                headers={
                    "content-type": "video/mp4",
                    "content-length": str(args.video.stat().st_size),
                },
            ).raise_for_status()
        completed = (
            client.post(f"/api/videos/{video}/complete").raise_for_status().json()
        )
        wait_ready(client, [video])
        ready = client.get(f"/api/videos/{video}").raise_for_status().json()
    engine = create_engine(get_settings().sync_database_url)
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
            SELECT id, transcript_checkpoint_key FROM video_chunks WHERE video_id = :video
        """),
            {"video": video},
        ).all()
    word_count = 0
    for _, key in rows:
        if not key:
            raise AssertionError("Ready chunk lacks a published checkpoint")
        with storage.internal_client().get_object(Bucket=storage.bucket(), Key=key)[
            "Body"
        ] as body:
            word_count += sum(
                len(u["words"]) for u in json.loads(body.read())["utterances"]
            )
    uploaded = datetime.fromisoformat(completed["upload_completed_at"])
    args.output.write_text(
        json.dumps(
            {
                "fixture_sha256": checksum,
                "duration_s": ready["duration_s"],
                "chunks": len(rows),
                "checkpoints_readable": len(rows),
                "words": word_count,
                "first_searchable_s": (
                    datetime.fromisoformat(ready["first_searchable_at"]) - uploaded
                ).total_seconds(),
                "ready_s": (
                    datetime.fromisoformat(ready["completed_at"]) - uploaded
                ).total_seconds(),
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
