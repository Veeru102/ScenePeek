"""Phase 1 feasibility, part 2: can a cheap zero-shot scorer realise the multi-scale ceiling?

The oracle (phase1_oracle.py) says multi-scale windows lift the R1@0.7 ceiling from 0.15 to ~0.8.
A ceiling is not a result: windows of different lengths must be *ranked*, and naive window scores
are length-biased (max-pooling favours long windows that contain a peak; mean-pooling favours
short ones). This measures realised R1/mAP with SigLIP (the frame model the index already uses)
on per-second frames of the QVH dev clips, for several layouts x window scorers, plus a
curve-based span extractor. Zero-shot, no training; every variant in the pre-declared grid is
reported (no selection on dev), and paired-bootstrap deltas vs the current-layout analogue are
Holm-corrected.

    backend/.venv/bin/python scripts/phase1_dense_siglip.py [--subset heldout --unseal-heldout]
    -> eval/results/phase1/dense_siglip.json, or eval/results/heldout/dense_siglip_heldout.json
       (+ per-clip embeddings cached under the media cache)
"""

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from PIL import Image
from scenepeek.core import storage
from scenepeek.core.config import get_settings
from scenepeek.eval import provenance
from scenepeek.eval.metrics import Range, mean_ap, recall_at_iou
from scenepeek.eval.report import holm, paired_bootstrap_test
from scenepeek.pipeline import media
from sqlalchemy import create_engine, text

LAYOUTS = {
    "fixed10": [(10, 1.0)],  # ~ the current segment unit
    "fixed10@50": [(10, 0.5)],
    "fixed20@75": [(20, 0.25)],
    "ms10-20-40@50": [(10, 0.5), (20, 0.5), (40, 0.5)],
    "ms6-12-24-48@50": [(6, 0.5), (12, 0.5), (24, 0.5), (48, 0.5)],
}
SCORERS = ("mean", "max", "contrast")
SPAN_DELTAS = (0.25, 0.5, 0.75)
BASE = "fixed10/mean"


def windows(n_sec: int, spec) -> list[tuple[int, int]]:
    out = set()
    for w, stride_frac in spec:
        w = min(w, n_sec)
        stride = max(1, round(w * stride_frac))
        a = 0
        while a + w <= n_sec:
            out.add((a, a + w))
            a += stride
        out.add((n_sec - w, n_sec))
    return sorted(out)


def score(sim: np.ndarray, a: int, b: int, how: str) -> float:
    inside = sim[a:b]
    if how == "mean":
        return float(inside.mean())
    if how == "max":
        return float(inside.max())
    outside = np.concatenate([sim[:a], sim[b:]])
    return float(
        inside.mean() - (outside.mean() if outside.size else 0.0)
    )  # inside-outside contrast


def nms(
    cands: list[tuple[float, int, int]], k: int = 10, thr: float = 0.7
) -> list[tuple[int, int]]:
    kept: list[tuple[int, int]] = []
    for _, a, b in sorted(cands, reverse=True):
        if all(_iou((a, b), x) < thr for x in kept):
            kept.append((a, b))
        if len(kept) == k:
            break
    return kept


def _iou(x, y) -> float:
    inter = max(0, min(x[1], y[1]) - max(x[0], y[0]))
    return inter / ((x[1] - x[0]) + (y[1] - y[0]) - inter)


def peak_spans(sim: np.ndarray, delta: float, k: int = 10) -> list[tuple[int, int]]:
    """Smooth the per-second curve, then grow a span around each local peak while the curve stays
    above peak - delta * (peak - median); spans ranked by their inside-outside contrast."""
    kernel = np.exp(-0.5 * (np.arange(-3, 4) / 1.0) ** 2)
    s = np.convolve(sim, kernel / kernel.sum(), mode="same")
    med = float(np.median(s))
    peaks = [
        i
        for i in range(len(s))
        if s[i] >= s[max(0, i - 1)] and s[i] >= s[min(len(s) - 1, i + 1)]
    ]
    cands = []
    for p in peaks:
        thr = s[p] - delta * (s[p] - med)
        a = p
        while a > 0 and s[a - 1] >= thr:
            a -= 1
        b = p + 1
        while b < len(s) and s[b] >= thr:
            b += 1
        cands.append((score(sim, a, b, "contrast"), a, b))
    return nms(cands, k)


def clip_embeddings(vid: str, video_id: str, cache: Path) -> tuple[np.ndarray, float]:
    """Per-second SigLIP embeddings of a whole clip (cached). Returns (emb[n_sec, d], embed seconds)."""
    f = cache / f"{vid}.npy"
    if f.exists():
        return np.load(f), 0.0
    from scenepeek.ml import siglip

    src = get_settings().cache_dir / video_id / "web.mp4"
    if not src.exists():
        storage.download_file(storage.web_key(video_id), src)
    dur = media.probe(src).duration_s
    tmp = cache / "frames" / vid
    paths = media.sample_frames(src, tmp, 0.0, dur, 1.0, 480)
    t0 = time.perf_counter()
    ims = [Image.open(p) for p in paths]
    emb = siglip.embed_images(ims).astype(np.float16)
    dt = time.perf_counter() - t0
    for im in ims:
        im.close()
    for p in paths:
        p.unlink()
    np.save(f, emb)
    return emb, dt


SUBSETS = {
    "dev": "eval/subsets/qvh_val_150.txt",
    "heldout": "eval/subsets/qvh_val_heldout_150.txt",
}


def main() -> None:
    from scenepeek.ml import siglip

    ap = argparse.ArgumentParser()
    ap.add_argument("--subset", choices=sorted(SUBSETS), default="dev")
    ap.add_argument(
        "--unseal-heldout", action="store_true", help="pre-registered runs only"
    )
    args = ap.parse_args()
    if args.subset == "heldout" and not args.unseal_heldout:
        raise SystemExit(
            "the held-out subset is sealed: pre-register, then pass --unseal-heldout"
        )

    s = get_settings()
    cache = s.cache_dir / "phase1_siglip"
    cache.mkdir(parents=True, exist_ok=True)
    want = set((ROOT / SUBSETS[args.subset]).read_text().split())
    other = set(
        (ROOT / SUBSETS["heldout" if args.subset == "dev" else "dev"])
        .read_text()
        .split()
    )
    val = ROOT / "data/qvhighlights/highlight_val_release.jsonl"
    rows = [json.loads(x) for x in val.read_text().splitlines()]
    rows = [r for r in rows if r["vid"] in want]
    assert not any(r["vid"] in other for r in rows)
    eng = create_engine(s.sync_database_url)
    with eng.connect() as c:
        vid_map = dict(
            c.execute(
                text(
                    "SELECT dv.external_id, v.id::text FROM dataset_videos dv JOIN datasets d ON d.id = dv.dataset_id "
                    "JOIN videos v ON v.id = dv.video_id WHERE d.name = 'qvhighlights' AND v.status = 'ready'"
                )
            ).all()
        )
        frames_indexed = dict(
            c.execute(
                text(
                    "SELECT video_id::text, count(*) FROM frames WHERE video_id = ANY(:v) GROUP BY 1"
                ),
                {"v": list(vid_map.values())},
            ).all()
        )
    rows = [r for r in rows if r["vid"] in vid_map]
    print(f"{len(rows)} {args.subset} queries with an indexed clip")

    methods = [f"{lay}/{sc}" for lay in LAYOUTS for sc in SCORERS] + [
        f"peak-span/d={d}" for d in SPAN_DELTAS
    ]
    per_q: dict[str, list[dict]] = {m: [] for m in methods}
    embed_s, n_frames = [], []
    for r in rows:
        emb, dt = clip_embeddings(r["vid"], vid_map[r["vid"]], cache)
        if dt:
            embed_s.append(dt)
        n_frames.append(len(emb))
        q = siglip.embed_text(r["query"])
        sim = emb.astype(np.float32) @ q
        n = len(sim)
        gt = [Range("c", a, b) for a, b in r["relevant_windows"]]
        for lay, spec in LAYOUTS.items():
            wins = windows(n, spec)
            for sc in SCORERS:
                ranked = nms([(score(sim, a, b, sc), a, b) for a, b in wins])
                per_q[f"{lay}/{sc}"].append(_metrics(ranked, gt))
        for d in SPAN_DELTAS:
            per_q[f"peak-span/d={d}"].append(_metrics(peak_spans(sim, d), gt))

    out = {
        "subset": args.subset,
        "git": provenance.git_state(),
        "n_queries": len(rows),
        "frames_per_clip_dense": statistics.mean(n_frames),
        "frames_per_clip_indexed": statistics.mean(
            frames_indexed.get(vid_map[r["vid"]], 0) for r in rows
        ),
        "siglip_seconds_per_clip": statistics.mean(embed_s) if embed_s else None,
        "device": __import__("scenepeek.ml.registry", fromlist=["device"]).device(),
        "methods": {},
    }
    tests = []
    for m in methods:
        agg = {
            k: statistics.mean(x[k] for x in per_q[m])
            for k in ("r1@0.5", "r1@0.7", "map", "mean_len")
        }
        out["methods"][m] = agg
        if m != BASE:
            for k in ("r1@0.5", "r1@0.7", "map"):
                d = [a[k] - b[k] for a, b in zip(per_q[m], per_q[BASE], strict=True)]
                mean, lo, hi, p = paired_bootstrap_test(d)
                tests.append((m, k, mean, lo, hi, p))
    adj = holm([t[5] for t in tests])
    out["deltas_vs_" + BASE] = [
        {"method": m, "metric": k, "delta": mean, "ci": [lo, hi], "p": p, "p_holm": pa}
        for (m, k, mean, lo, hi, p), pa in zip(tests, adj, strict=True)
    ]
    out["per_query"] = {
        m: {str(r["qid"]): x for r, x in zip(rows, per_q[m], strict=True)}
        for m in methods
    }
    dest = ROOT / (
        "eval/results/phase1/dense_siglip.json"
        if args.subset == "dev"
        else "eval/results/heldout/dense_siglip_heldout.json"
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=1))
    print(f"\n{'method':<28} R1@0.5  R1@0.7  mAP    mean span (s)")
    for m, a in out["methods"].items():
        print(
            f"{m:<28} {a['r1@0.5']:.3f}   {a['r1@0.7']:.3f}   {a['map']:.3f}  {a['mean_len']:.1f}"
        )
    print(
        f"\nframes/clip dense {out['frames_per_clip_dense']:.0f} vs indexed {out['frames_per_clip_indexed']:.1f}"
    )


def _metrics(ranked, gt) -> dict:
    hits = [Range("c", float(a), float(b)) for a, b in ranked]
    return {
        "r1@0.5": recall_at_iou(hits, gt, 1, 0.5),
        "r1@0.7": recall_at_iou(hits, gt, 1, 0.7),
        "map": mean_ap(hits, gt),
        "mean_len": float(hits[0].end_s - hits[0].start_s) if hits else 0.0,
    }


if __name__ == "__main__":
    main()
