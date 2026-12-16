"""Build the chapter-grounding benchmark: uploader-written YouTube chapters as third-party queries
over lectures and tutorials, where answers live in speech and on-screen text.

Rules are fixed here before any video is screened or any system output is seen (2026-12-08).

Source pools (VidChapters-7M official splits, Yang et al. 2023; ID lists in data/vidchapters/):
    train  <- VidChapters train IDs   (fitting learned components)
    dev    <- VidChapters val IDs     (development)
    test   <- VidChapters test IDs    (sealed; pre-registered runs only)
Each pool is shuffled with a fixed seed and screened in order until its target is met.

Video rules
  * available; YouTube category in {Education, Science & Technology, Howto & Style}
  * 240 s <= duration <= 1200 s
  * English: metadata language empty or "en*", and >= 90 % ASCII in title
  * chapters are the uploader's: >= 80 % of chapter start times appear as timestamps in the
    description (rejects YouTube's auto-generated chapters, which may derive from ASR)
  * >= 2 usable chapters (below); at most one video per channel per split
  * channel separation: a dev video's channel is not in train; a test video's channel is in
    neither train nor dev
Chapter (query) rules
  * 10 s <= length <= 50 % of the video
  * title cleaned of leading numbering / timestamps ("1.", "02 -", "Step 3:", "0:45")
  * >= 2 content words (alphabetic, >= 3 letters, not generic); not a generic title
    (intro, outro, summary, conclusion, q&a, sponsor, ...); >= 90 % ASCII
  * duplicate titles within a video dropped; at most 5 chapters per video (seeded sample)
Ground truth: the chapter's [start, end). Metrics are pre-declared in eval/PROTOCOL.md.

    backend/.venv/bin/python scripts/build_chapters_benchmark.py screen   # resumable, caches metadata
    backend/.venv/bin/python scripts/build_chapters_benchmark.py build    # -> eval/benchmarks/chapters/*.jsonl
"""

import json
import os
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/vidchapters"
OUT = ROOT / "eval/benchmarks/chapters"
POOLS = {"train": "train.json", "dev": "val.json", "test": "test.json"}
TARGET = {"train": 100, "dev": 40, "test": 80}
MAX_TRANSIENT = 3  # amendment 2026-12-08, eval/PROTOCOL.md
ORDER = ("train", "dev", "test")
CATEGORIES = {"Education", "Science & Technology", "Howto & Style"}
GENERIC = {
    "intro", "introduction", "outro", "conclusion", "conclusions", "summary", "recap", "end",
    "ending", "credits", "thanks", "thank", "sponsor", "sponsored", "subscribe", "questions",
    "question", "answer", "answers", "start", "beginning", "begin", "final", "thoughts", "wrap",
    "bonus", "overview", "part", "step", "chapter", "section", "video", "channel", "welcome",
    "hello", "update", "updates", "announcement", "disclaimer", "preview", "teaser", "results",
}  # fmt: skip
GENERIC_TITLES = re.compile(
    r"^(intro(duction)?|outro|conclusions?|summary|recap|q\s*&\s*a|q and a|final thoughts|wrap[- ]?up"
    r"|thanks for watching|closing( remarks)?|end( screen)?|bonus|sponsor.*|overview|start|begin(ning)?)$"
)
LEADING = re.compile(
    r"^\s*((step|part|chapter|section)\s*\d+\s*[:.)\-–]?|\d{1,2}(:\d{2}){1,2}|\d+\s*[.):\-–])\s*",
    re.IGNORECASE,
)
STAMP = re.compile(r"(?<!\d)(\d{1,2}:)?\d{1,2}:\d{2}(?!\d)")


def ascii_ratio(s: str) -> float:
    return sum(c.isascii() for c in s) / max(1, len(s))


def clean(title: str) -> str:
    t = title.strip()
    for _ in range(2):
        t = LEADING.sub("", t).strip(" -–—:|.")
    return " ".join(t.split())


def usable(title: str) -> bool:
    if ascii_ratio(title) < 0.9 or GENERIC_TITLES.match(title.lower()):
        return False
    words = [
        w
        for w in re.findall(r"[A-Za-z]+", title.lower())
        if len(w) >= 3 and w not in GENERIC
    ]
    return len(words) >= 2


def stamps(desc: str) -> set[int]:
    out = set()
    for m in STAMP.finditer(desc or ""):
        parts = [int(x) for x in m.group(0).split(":")]
        out.add(
            parts[0] * 3600 + parts[1] * 60 + parts[2]
            if len(parts) == 3
            else parts[0] * 60 + parts[1]
        )
    return out


def meta(yid: str) -> dict:
    import yt_dlp

    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "socket_timeout": 20,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            i = y.extract_info(f"https://www.youtube.com/watch?v={yid}", download=False)
    except Exception as e:  # noqa: BLE001
        return {"id": yid, "ok": False, "error": str(e)[:200]}
    keep = (
        "title",
        "channel_id",
        "categories",
        "duration",
        "language",
        "description",
        "chapters",
    )
    return {"id": yid, "ok": True, **{k: i.get(k) for k in keep}}


def video_ok(m: dict) -> list[dict] | None:
    if not m.get("ok") or not set(m.get("categories") or []) & CATEGORIES:
        return None
    dur = m.get("duration") or 0
    lang = (m.get("language") or "").lower()
    if (
        not 240 <= dur <= 1200
        or (lang and not lang.startswith("en"))
        or ascii_ratio(m.get("title") or "") < 0.9
    ):
        return None
    ch = m.get("chapters") or []
    if len(ch) < 2:
        return None
    st = stamps(m.get("description") or "")
    if sum(round(c["start_time"]) in st for c in ch) < 0.8 * len(ch):
        return None
    out, seen = [], set()
    for c in ch:
        t = clean(c.get("title") or "")
        a, b = float(c["start_time"]), float(c["end_time"])
        if not 10 <= b - a <= 0.5 * dur or not usable(t) or t.lower() in seen:
            continue
        seen.add(t.lower())
        out.append({"title": t, "start": a, "end": b})
    return out if len(out) >= 2 else None


def transient(m: dict) -> bool:
    """Bot checks / rate limits are not unavailability: such ids are screened again."""
    e = (m.get("error") or "").lower()
    if (
        "confirm your age" in e or "please sign in" in e
    ):  # age-restricted / members-only: permanent
        return False
    return not m.get("ok") and any(
        k in e for k in ("bot", "cookies", "429", "rate", "timed out")
    )


def load_cache(split: str) -> dict[str, dict]:
    f = DATA / f"meta_{split}.jsonl"
    out: dict[str, dict] = {}
    tries: dict[str, int] = {}
    for x in f.open() if f.exists() else []:
        m = json.loads(x)
        out[m["id"]] = m  # the last attempt wins
        tries[m["id"]] = tries.get(m["id"], 0) + transient(m)
    # bot-checked on MAX_TRANSIENT separate passes: this id persistently demands sign-in (unavailable)
    return {k: v for k, v in out.items() if not transient(v) or tries[k] >= MAX_TRANSIENT}


def screen(split: str, max_screen: int) -> None:
    ids = json.loads((DATA / POOLS[split]).read_text())
    ids = sorted(ids if isinstance(ids, list) else ids.keys())
    random.Random(f"scenepeek-chapters-{split}").shuffle(ids)
    cache = DATA / f"meta_{split}.jsonl"
    done = set(load_cache(split))
    todo = [i for i in ids[:max_screen] if i not in done]
    with (
        cache.open("a") as f,
        ThreadPoolExecutor(int(os.environ.get("SCREEN_THREADS", "6"))) as pool,
    ):
        for n, m in enumerate(pool.map(meta, todo), 1):
            f.write(json.dumps(m) + "\n")
            f.flush()
            if n % 50 == 0:
                print(split, n, "/", len(todo), flush=True)


def build() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    taken_channels: set[str] = set()
    stats = {}
    for split in ORDER:
        ids = json.loads((DATA / POOLS[split]).read_text())
        ids = sorted(ids if isinstance(ids, list) else ids.keys())
        random.Random(f"scenepeek-chapters-{split}").shuffle(ids)
        cache = load_cache(split)
        rows, chans, screened = [], set(), 0
        for yid in ids:
            if len(chans) >= TARGET[split] or yid not in cache:
                break  # target met, or the first unscreened id (screening follows the shuffled order)
            screened += 1
            m = cache[yid]
            chs = video_ok(m)
            if (
                chs is None
                or m["channel_id"] in chans
                or m["channel_id"] in taken_channels
            ):
                continue
            chans.add(m["channel_id"])
            rng = random.Random(f"scenepeek-chapters-{yid}")
            pick = sorted(rng.sample(range(len(chs)), min(5, len(chs))))
            for j in pick:
                c = chs[j]
                rows.append({
                    "qid": f"{yid}#{j}", "vid": yid, "query": c["title"], "duration": m["duration"],
                    "relevant_windows": [[c["start"], c["end"]]], "channel_id": m["channel_id"],
                    "category": (m.get("categories") or [None])[0],
                })  # fmt: skip
        taken_channels |= chans
        with (OUT / f"{split}.jsonl").open("w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        stats[split] = {"screened": screened, "videos": len(chans), "queries": len(rows),
                        "target_met": len(chans) >= TARGET[split]}  # fmt: skip
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "screen":
        for sp in sys.argv[2:] or ORDER:
            screen(sp, int(dict(TARGET)[sp] * 25))
    else:
        build()
