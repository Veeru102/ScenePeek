"""Compare bounded evidence refinement with indexed evidence on natural and controlled sources."""

import argparse
import asyncio
import hashlib
import json
import statistics
import subprocess
from pathlib import Path
from uuid import UUID

import httpx
from phase4_sequence_benchmark import FRESH, wait_ready
from scenepeek.core.db import get_sessionmaker
from scenepeek.search.phrase_evidence import phrase_hits

ROOT = Path(__file__).resolve().parents[1]
ARMS = {
    "semantic": {},
    "indexed_literal": {"literal": True},
    "selective": {"literal": True, "require_evidence": True, "refine_ocr": True},
}


def index_sources(client, directory, sources):
    manifest = directory / "library.json"
    if manifest.exists():
        return json.loads(manifest.read_text())
    library = {}
    for name, source in sources.items():
        path = directory / source["file"]
        with path.open("rb") as media:
            if hashlib.file_digest(media, "sha256").hexdigest() != source["sha256"]:
                raise ValueError(f"Source hash mismatch: {name}")
        # Keep ingest beneath the local object store's problematic large-object range path.
        rendition = path.with_name(path.stem + "-evaluation.mp4")
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(path),
                "-c:v",
                "libx264",
                "-b:v",
                "260k",
                "-maxrate",
                "280k",
                "-bufsize",
                "560k",
                "-c:a",
                "aac",
                "-b:a",
                "48k",
                "-movflags",
                "+faststart",
                str(rendition),
            ],
            check=True,
            capture_output=True,
        )
        path = rendition
        target = (
            client.post(
                "/api/videos",
                json={
                    "filename": path.name,
                    "title": f"Phase 5 NASA {name}",
                },
            )
            .raise_for_status()
            .json()
        )
        with path.open("rb") as media:
            client.put(
                target["upload_url"],
                content=media,
                headers={
                    "content-type": "video/mp4",
                    "content-length": str(path.stat().st_size),
                },
            ).raise_for_status()
        video = target["video_id"]
        client.post(f"/api/videos/{video}/complete").raise_for_status()
        library[name] = video
    manifest.write_text(json.dumps(library, indent=2) + "\n")
    return library


def controlled_queries():
    rows = []
    for i, (kind, first, second) in enumerate(FRESH):
        row = {
            "id": str(i),
            "kind": kind,
            "first": first,
            "second": second,
            "first_source": "ocr",
            "second_source": "speech",
            "max_gap_s": 8,
        }
        if kind == "positive":
            row.update(video=str(i), first_window=[0, 12], second_window=[13, 25])
        rows.append(row)
    return rows


def correct_span(hit, window):
    a, b = hit["start_s"], hit["end_s"]
    c, d = window
    return max(0, min(b, d) - max(a, c)) >= 0.3 * (max(b, d) - min(a, c))


def assess(result, row, target):
    hit = result["hits"][0] if result["hits"] else None
    grounded = evidence_correct = False
    if hit and target == hit["first"]["video"]["id"] == hit["second"]["video"]["id"]:
        grounded = all(
            correct_span(hit[event], row[f"{event}_window"])
            for event in ("first", "second")
        )
        evidence_correct = all(
            row[f"{event}_window"][0]
            <= (hit[event]["start_s"] + hit[event]["end_s"]) / 2
            <= row[f"{event}_window"][1]
            for event in ("first", "second")
        )
    return {
        "accepted": hit is not None,
        "joint_iou30": grounded,
        "joint_midpoint": evidence_correct,
        "ms": result["timings_ms"]["total"],
        "refinement": result["refinement"],
        "top": {e: [hit[e]["start_s"], hit[e]["end_s"]] for e in ("first", "second")}
        if hit
        else None,
    }


def evaluate(client, queries, library, corpus):
    output = []
    for row in queries:
        first, second = row["first"], row["second"]
        target = library.get(row.get("video"))
        body = {
            "video_ids": corpus,
            "first": first,
            "second": second,
            "max_gap_s": row["max_gap_s"],
        }
        results = {}
        for arm, options in ARMS.items():
            payload = dict(body)
            if options.get("literal"):
                payload.update(
                    first_source=row["first_source"], second_source=row["second_source"]
                )
                payload.update({k: v for k, v in options.items() if k != "literal"})
            else:
                for event in ("first", "second"):
                    cue = (
                        "On-screen text"
                        if row[f"{event}_source"] == "ocr"
                        else "Someone says"
                    )
                    payload[event] = f"{cue} {row[event]}"
            result = (
                client.post("/api/search/sequence", json=payload)
                .raise_for_status()
                .json()
            )
            results[arm] = assess(result, row, target)
        output.append({"id": row["id"], "kind": row["kind"], "arms": results})
    return output


async def indexed_coverage(queries, library, corpus):
    output = {}
    async with get_sessionmaker()() as session:
        for row in queries:
            if row["kind"] != "positive":
                continue
            video_id = UUID(library[row["video"]])
            flags = {}
            for event in ("first", "second"):
                hits = await phrase_hits(
                    session,
                    row[event],
                    row[f"{event}_source"],
                    list(map(UUID, corpus)),
                    40,
                )
                a, b = row[f"{event}_window"]
                flags[event] = {
                    "video": any(h.video.id == video_id for h in hits),
                    "midpoint": any(
                        h.video.id == video_id and a <= (h.start_s + h.end_s) / 2 <= b
                        for h in hits
                    ),
                    "iou30": any(
                        h.video.id == video_id
                        and correct_span(
                            {"start_s": h.start_s, "end_s": h.end_s}, [a, b]
                        )
                        for h in hits
                    ),
                }
            output[row["id"]] = flags
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8016")
    parser.add_argument("--controlled", action="store_true")
    args = parser.parse_args()
    with httpx.Client(base_url=args.url, timeout=120) as client:
        if args.controlled:
            raw = json.loads((args.directory / "library.json").read_text())
            corpus = [v for group in raw.values() for v in group]
            library = {k: v[0] for k, v in raw.items()}
            queries = controlled_queries()
        else:
            spec = json.loads(
                (ROOT / "eval/benchmarks/phase5_natural.json").read_text()
            )
            library = index_sources(client, args.directory, spec["sources"])
            corpus = list(library.values())
            queries = spec["queries"]
        wait_ready(client, corpus)
        client.post(
            "/api/search", json={"q": "warm up", "video_ids": corpus}
        ).raise_for_status()
        rows = evaluate(client, queries, library, corpus)
    coverage = asyncio.run(indexed_coverage(queries, library, corpus))
    median_ms = {
        arm: statistics.median(r["arms"][arm]["ms"] for r in rows) for arm in ARMS
    }
    args.output.write_text(
        json.dumps(
            {
                "videos": len(corpus),
                "median_ms": median_ms,
                "indexed_proposal_coverage": coverage,
                "rows": rows,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
