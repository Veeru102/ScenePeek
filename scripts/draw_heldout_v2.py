"""Draw the QVHighlights held-out v2 subset with source-video separation (run once, 2026-12-08).

Unit of sampling: the source YouTube video. Every val clip of a drawn source video is held out;
no source video with a clip in the dev subset or held-out v1 is eligible. (QVHighlights train and
val share no source video.) Writes eval/subsets/qvh_val_heldout_v2.txt.
"""

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET_CLIPS = 300


def yt(clip: str) -> str:
    return clip.rsplit("_", 2)[0]


def main() -> None:
    val = [json.loads(x) for x in open(ROOT / "data/qvhighlights/highlight_val_release.jsonl")]
    used = {
        yt(x.strip())
        for f in ("qvh_val_150.txt", "qvh_val_heldout_150.txt")
        for x in open(ROOT / "eval/subsets" / f)
        if x.strip()
    }
    clips: dict[str, set[str]] = {}
    for r in val:
        if yt(r["vid"]) not in used:
            clips.setdefault(yt(r["vid"]), set()).add(r["vid"])
    order = sorted(clips)
    random.Random("scenepeek-heldout-v2").shuffle(order)
    out: list[str] = []
    for y in order:
        if len(out) >= TARGET_CLIPS:
            break
        out.extend(sorted(clips[y]))
    (ROOT / "eval/subsets/qvh_val_heldout_v2.txt").write_text("\n".join(sorted(out)) + "\n")
    n_src = len({yt(c) for c in out})
    print(f"eligible source videos {len(clips)}; drew {n_src} source videos, {len(out)} clips")


if __name__ == "__main__":
    main()
