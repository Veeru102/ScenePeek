"""Generate and index fresh controlled OCR/speech sequences, then query the whole fixture library."""

import argparse
import json
import statistics
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
from scenepeek.search.composition import ATOMIC_LIMIT, match_sequences

EVENT_S = 12
GAP_S = 1
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"
DEVELOPMENT = (
    ("positive", "copper lighthouse", "silent avalanche"),
    ("positive", "violet compass", "silver pier"),
    ("positive", "marble orchard", "distant glacier"),
    ("reverse", "paper telescope", "granite harbor"),
    ("reverse", "golden lantern", "frozen meadow"),
    ("reverse", "wooden sextant", "desert thunder"),
    ("missing", "crimson umbrella", "velvet horizon"),
    ("missing", "ceramic anchor", "winter canyon"),
    ("missing", "bronze windmill", "quiet summit"),
    ("cross_video", "indigo satellite", "hidden waterfall"),
    ("cross_video", "amber staircase", "broken glacier"),
    ("cross_video", "crystal sundial", "distant volcano"),
)


FRESH = (
    ("positive", "scarlet buoy", "wandering comet"),
    ("positive", "ivory domino", "midnight rainfall"),
    ("positive", "opal pyramid", "northern canyon"),
    ("reverse", "purple feather", "morning tornado"),
    ("reverse", "cobalt violin", "autumn sunrise"),
    ("reverse", "jade rocket", "summer snowfall"),
    ("missing", "silver hammock", "distant blizzard"),
    ("missing", "brass kettle", "woodland eclipse"),
    ("missing", "ruby submarine", "arctic horizon"),
    ("cross_video", "yellow hourglass", "southern cyclone"),
    ("cross_video", "iron carousel", "hidden ravine"),
    ("cross_video", "magenta windbreaker", "winter moonlight"),
)


def run(*cmd):
    subprocess.run(cmd, check=True, capture_output=True)


def render(work, name, events):
    clips = []
    for i, (channel, phrase, duration) in enumerate(events):
        path = work / f"{name}-{i}.mp4"
        color = (
            "navy"
            if channel == "ocr"
            else "darkgreen"
            if channel == "speech"
            else "black"
        )
        cmd = [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color={color}:s=640x360:r=12",
        ]
        if channel == "speech":
            audio = path.with_suffix(".aiff")
            run("say", "-o", str(audio), f"{phrase}. The phrase is {phrase}. {phrase}.")
            cmd += ["-i", str(audio), "-af", "apad"]
        else:
            cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono"]
        if channel == "ocr":
            cmd += [
                "-vf",
                (
                    f"drawtext=fontfile={FONT}:text={phrase}:fontcolor=white:"
                    "fontsize=42:x=(w-tw)/2:y=(h-th)/2"
                ),
            ]
        run(
            *cmd,
            "-t",
            str(duration),
            "-ac",
            "1",
            "-ar",
            "44100",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(path),
        )
        clips.append(path)
    manifest = work / f"{name}.txt"
    manifest.write_text("".join(f"file '{path.name}'\n" for path in clips))
    output = work / f"{name}.mp4"
    run(
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(manifest),
        "-c",
        "copy",
        str(output),
    )
    return output


def create_library(client, work, cases):
    manifest = work / "library.json"
    if manifest.exists():
        return json.loads(manifest.read_text())
    library = {}
    for index, (kind, first, second) in enumerate(cases):
        a, b = ("ocr", first, EVENT_S), ("speech", second, EVENT_S)
        blank = ("blank", "", GAP_S)
        clips = {
            "positive": [[a, blank, b]],
            "reverse": [[b, blank, a]],
            "missing": [[a, blank, ("speech", "ordinary neutral narration", EVENT_S)]],
            "cross_video": [[a], [b]],
        }[kind]
        ids = []
        for j, events in enumerate(clips):
            name = f"phase4-controlled-{index:02}-{j}"
            path = render(work, name, events)
            body = {"filename": path.name, "title": name}
            target = client.post("/api/videos", json=body).raise_for_status().json()
            with path.open("rb") as media:
                client.put(
                    target["upload_url"],
                    content=media,
                    headers={
                        "content-type": "video/mp4",
                        "content-length": str(path.stat().st_size),
                    },
                ).raise_for_status()
            vid = target["video_id"]
            client.post(f"/api/videos/{vid}/complete").raise_for_status()
            ids.append(vid)
        library[str(index)] = ids
        print(f"Uploaded {index + 1}/{len(cases)}", flush=True)
    manifest.write_text(json.dumps(library, indent=2) + "\n")
    return library


def wait_ready(client, corpus):
    deadline = time.monotonic() + 900
    pending = set(corpus)
    while pending and time.monotonic() < deadline:
        for video in list(pending):
            row = client.get(f"/api/videos/{video}").raise_for_status().json()
            if row["status"] == "ready":
                pending.remove(video)
            elif row["status"] == "failed":
                raise RuntimeError(f"{video}: {row.get('error')}")
        if pending:
            time.sleep(5)
    if pending:
        raise TimeoutError(f"Indexing incomplete for {len(pending)} videos")


def hit(row):
    return SimpleNamespace(
        start_s=row["start_s"],
        end_s=row["end_s"],
        video=SimpleNamespace(id=row["video"]["id"]),
    )


def run_search(client, query, corpus):
    response = client.post(
        "/api/search", json={"q": query, "limit": ATOMIC_LIMIT, "video_ids": corpus}
    )
    return response.raise_for_status().json()


def overlaps(hit, window):
    left, right = window
    intersection = max(0, min(hit.end_s, right) - max(hit.start_s, left))
    union = max(hit.end_s, right) - min(hit.start_s, left)
    return intersection >= 0.3 * union


def pack_pair(match):
    return (match.first, match.second) if match else None


def correctly_grounded(pair, target):
    return bool(
        pair
        and pair[0].video.id == pair[1].video.id == target
        and overlaps(pair[0], (0, EVENT_S))
        and overlaps(pair[1], (EVENT_S + GAP_S, 2 * EVENT_S + GAP_S))
    )


def run_cases(client, library, corpus, cases, max_gap_s):
    rows = []
    for index, (kind, first, second) in enumerate(cases):
        left_query, right_query = f"On-screen text {first}", f"Someone says {second}"
        target = library[str(index)][0] if kind == "positive" else None
        seq = (
            client.post(
                "/api/search/sequence",
                json={
                    "first": left_query,
                    "second": right_query,
                    "video_ids": corpus,
                    "max_gap_s": max_gap_s,
                    "limit": 10,
                },
            )
            .raise_for_status()
            .json()
        )
        literal = (
            client.post(
                "/api/search/sequence",
                json={
                    "first": first,
                    "second": second,
                    "first_source": "ocr",
                    "second_source": "speech",
                    "video_ids": corpus,
                    "max_gap_s": max_gap_s,
                    "limit": 10,
                },
            )
            .raise_for_status()
            .json()
        )
        literal_pair = (
            tuple(hit(literal["hits"][0][k]) for k in ("first", "second"))
            if literal["hits"]
            else None
        )
        left = run_search(client, left_query, corpus)
        right = run_search(client, right_query, corpus)
        left_hits, right_hits = ([hit(h) for h in r["hits"]] for r in (left, right))
        started = time.perf_counter()
        unordered = match_sequences(left_hits, right_hits, 0, max_gap_s, ordered=False)
        unordered_ms = (time.perf_counter() - started) * 1000
        ordered = match_sequences(
            left_hits, right_hits, 0, max_gap_s, reject_reverse=False
        )
        unsplit = run_search(client, f"{left_query} before {right_query}", corpus)
        combined = [hit(h) for h in unsplit["hits"]]
        seq_pair = (
            tuple(hit(seq["hits"][0][k]) for k in ("first", "second"))
            if seq["hits"]
            else None
        )
        pairs = {
            "unordered": pack_pair(unordered[0]) if unordered else None,
            "ordered_only": pack_pair(ordered[0]) if ordered else None,
            "sequence": seq_pair,
            "literal": literal_pair,
        }
        unsplit_top = combined[0] if combined else None
        # Give the unsplit arm credit for a single envelope with both event midpoints.
        unsplit_grounded = bool(
            target
            and unsplit_top
            and unsplit_top.video.id == target
            and unsplit_top.start_s <= EVENT_S / 2
            and unsplit_top.end_s >= EVENT_S * 1.5 + GAP_S
        )
        rows.append(
            {
                "kind": kind,
                "candidate_video_coverage": bool(
                    target
                    and any(h.video.id == target for h in left_hits)
                    and any(h.video.id == target for h in right_hits)
                ),
                "candidate_span_coverage": bool(
                    target
                    and any(
                        h.video.id == target and overlaps(h, (0, EVENT_S))
                        for h in left_hits
                    )
                    and any(
                        h.video.id == target
                        and overlaps(h, (EVENT_S + GAP_S, 2 * EVENT_S + GAP_S))
                        for h in right_hits
                    )
                ),
                "grounded": {
                    "unsplit": unsplit_grounded,
                    **{
                        arm: bool(target and correctly_grounded(pair, target))
                        for arm, pair in pairs.items()
                    },
                },
                "accepted": {
                    "unsplit": bool(unsplit_top),
                    **{arm: pair is not None for arm, pair in pairs.items()},
                },
                "evidence_center_correct": {
                    arm: bool(
                        target
                        and pair
                        and all(
                            ev.video.id == target
                            and a <= (ev.start_s + ev.end_s) / 2 < b
                            for ev, (a, b) in zip(
                                pair,
                                ((0, EVENT_S), (EVENT_S + GAP_S, 2 * EVENT_S + GAP_S)),
                                strict=True,
                            )
                        )
                    )
                    for arm, pair in pairs.items()
                },
                "latency_ms": {
                    "unsplit": unsplit["timings_ms"]["total"],
                    "unordered": left["timings_ms"]["total"]
                    + right["timings_ms"]["total"]
                    + unordered_ms,
                    "sequence": seq["timings_ms"]["total"],
                    "literal": literal["timings_ms"]["total"],
                    "match": seq["timings_ms"]["match"],
                },
            }
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8014")
    parser.add_argument("--development", action="store_true")
    parser.add_argument("--max-gap-s", type=float, default=8)
    args = parser.parse_args()
    cases = DEVELOPMENT if args.development else FRESH
    args.work.mkdir(parents=True, exist_ok=True)
    with httpx.Client(base_url=args.url, timeout=120) as client:
        library = create_library(client, args.work, cases)
        corpus = [video for ids in library.values() for video in ids]
        wait_ready(client, corpus)
        run_search(client, "warm up query encoders", corpus)
        rows = run_cases(client, library, corpus, cases, args.max_gap_s)
    p50 = {
        arm: statistics.median(r["latency_ms"][arm] for r in rows)
        for arm in rows[0]["latency_ms"]
    }
    p95 = {
        arm: statistics.quantiles(
            [r["latency_ms"][arm] for r in rows], n=100, method="inclusive"
        )[94]
        for arm in p50
    }
    args.output.write_text(
        json.dumps(
            {
                "corpus_videos": len(corpus),
                "max_gap_s": args.max_gap_s,
                "p50_ms": p50,
                "p95_ms": p95,
                "queries": rows,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
