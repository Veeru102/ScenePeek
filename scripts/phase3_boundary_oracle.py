"""Phase 3 feasibility: is localisation limited by boundary extraction or by the representations?

Video scope (the right video is given), on cached dev libraries. For each per-second score curve
(raw SigLIP similarity, the shipped temporal model qc_loc, and for text-bearing sets the best
transcript / OCR channel), we compare decoders that see the same curve:

    peak-span        the shipped rule (threshold around the peak, delta 0.5)
    ridge            learned start/end offsets on the frozen Tempo curve
    prior-length     the window of the training-set median length (as a fraction of the video for
                     chapters, in seconds for QVH) with the highest mean score: a non-learned
                     stand-in for a duration-aware boundary head
    oracle-length    the window of the ground-truth length with the highest mean score
    oracle-threshold the best IoU over every threshold of the region grown around the peak
    oracle-anchor    a ground-truth-length span centred on the curve's peak

and two representation measures that no decoder can change:

    auroc            per-second ranking of in-moment vs out-of-moment seconds
    prec@gt          fraction of the |GT| highest-scoring seconds that fall inside the moment

The oracle decoders quantify headroom under specific label-assisted rules. Dev data only
(the retired Phase 2 sets included).

    backend/.venv/bin/python scripts/phase3_boundary_oracle.py
Writes eval/results/phase3/boundary_oracle.json.
"""

import json
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np
from phase2_eval_local import run_model
from scenepeek.search import evidence, localize, tempo

EX = ROOT / "data/features/examples"
SETS = {
    "qvh_dev": ["qvh_val.pkl", "qvh_val_v1dev.pkl"],
    "qvh_v2": ["p3_qvh_v2_a.pkl"],
    "chapters_dev": ["p2_chapters_dev.pkl"],
    "chapters_test": ["p3_chapters_test_a.pkl"],
    "human": ["human.pkl"],
}


def load(files: list[str]) -> list[dict]:
    out, seen = [], set()
    for f in files:
        for e in pickle.loads((EX / f).read_bytes()):
            if e["qid"] not in seen:
                seen.add(e["qid"])
                out.append(e)
    return out


def iou(a: tuple[float, float], b: tuple[float, float]) -> float:
    inter = max(0.0, min(a[1], b[1]) - max(a[0], b[0]))
    return inter / max(1e-9, max(a[1], b[1]) - min(a[0], b[0]))


def best_iou(span, gt) -> float:
    return max(iou(span, g) for g in gt)


def centre_in(span, gt) -> float:
    c = (span[0] + span[1]) / 2
    return float(any(a <= c < b for a, b in gt))


def window(curve: np.ndarray, ts: np.ndarray, L: float) -> tuple[float, float]:
    """The window of length L seconds (on the 1 s grid) with the highest mean score."""
    n = len(curve)
    w = int(max(1, min(n, round(L))))
    c = np.concatenate([[0.0], np.cumsum(curve)])
    means = (c[w:] - c[:-w]) / w
    i = int(np.argmax(means))
    return float(ts[i]), float(ts[i]) + w


def grown(curve: np.ndarray, ts: np.ndarray, thr: float) -> tuple[float, float]:
    p = int(np.argmax(curve))
    a = b = p
    while a > 0 and curve[a - 1] >= thr:
        a -= 1
    while b < len(curve) - 1 and curve[b + 1] >= thr:
        b += 1
    return float(ts[a]), float(ts[b]) + 1


def auroc(curve: np.ndarray, inside: np.ndarray) -> float | None:
    pos, neg = curve[inside], curve[~inside]
    if len(pos) == 0 or len(neg) == 0:
        return None
    ordered = np.sort(neg)
    below = np.searchsorted(ordered, pos, side="left")
    through = np.searchsorted(ordered, pos, side="right")
    return float(((below + through) / 2).mean() / len(neg))


def curves(e: dict, m: tempo.Tempo) -> dict[str, np.ndarray]:
    F = e["F"].astype(np.float32)
    out = {"siglip": F @ e["q_sig"], "learned": run_model(m, e)}
    if e["segs"]:
        seg = evidence.segment_curves(e["ts"], e["segs"], e["text"], e["q_bge"])
        for ch in ("text", "lexical", "ocr"):
            if seg["masks"].get(ch):
                out[ch] = np.asarray(seg["curves"][ch], dtype=np.float64)
    return out


def prior_length(name: str) -> tuple[str, float]:
    """Median ground-truth length on the matching *train* data (never the evaluated set)."""
    if name.startswith("chapters") or name == "human":
        tr = pickle.loads((EX / "p2_chapters_train.pkl").read_bytes())
        fr = [(b - a) / (float(e["ts"][-1]) + 1) for e in tr for a, b in e["gt"]]
        return "frac", float(np.median(fr))
    tr = pickle.loads((EX / "qvh_train.pkl").read_bytes())
    return "sec", float(np.median([b - a for e in tr for a, b in e["gt"]]))


def boundary_inputs(cv: np.ndarray, ts: np.ndarray) -> tuple[np.ndarray, float]:
    """Predict signed offsets from the midpoint of the top shipping proposal."""
    widths = []
    for delta in (0.25, 0.5, 0.75, 1.0):
        _, a, b = localize.peak_spans(cv, delta, 1)[0]
        widths.append(float(ts[b - 1] + 1 - ts[a]))
        if delta == 0.5:
            center = float((ts[a] + ts[b - 1] + 1) / 2)
    duration = float(ts[-1] + 1)
    x = np.array(
        [
            1,
            np.log(duration),
            center / duration,
            localize.sharpness(cv),
            *np.log1p(widths),
        ]
    )
    return x, center


def fit_boundaries(name: str, model: tempo.Tempo) -> np.ndarray:
    cache = (
        "p2_chapters_train.pkl"
        if name.startswith("chapters") or name == "human"
        else "qvh_train.pkl"
    )
    inputs, targets = [], []
    for e in load([cache]):
        ts = np.asarray(e["ts"])
        x, center = boundary_inputs(run_model(model, e), ts)
        a, b = min(e["gt"], key=lambda g: abs(sum(g) / 2 - center))
        inputs.append(x)
        targets.append([(a - center) / (ts[-1] + 1), (b - center) / (ts[-1] + 1)])
    X = np.stack(inputs)
    return np.linalg.solve(X.T @ X + np.diag([0, 1, 1, 1, 1, 1, 1, 1]), X.T @ targets)


def analyse(name: str, exs: list[dict], m: tempo.Tempo) -> dict:
    kind, prior = prior_length(name)
    coef = fit_boundaries(name, m)
    rows: dict[str, dict[str, list[float]]] = {}
    for e in exs:
        e = dict(e, text=e.get("text", ""))
        ts = np.asarray(e["ts"], dtype=np.float64)
        gt = e["gt"]
        inside = np.array([any(a <= t < b for a, b in gt) for t in ts])
        n_in = int(inside.sum())
        dur = float(ts[-1]) + 1
        L_prior = prior * dur if kind == "frac" else prior
        g_main = max(gt, key=lambda g: g[1] - g[0])
        for ch, cv in curves(e, m).items():
            cv = np.asarray(cv, dtype=np.float64)
            r = rows.setdefault(ch, {})

            def add(k: str, v: float | None, r=r) -> None:
                if v is not None:
                    r.setdefault(k, []).append(v)

            sp = localize.peak_spans(cv, 0.5, 1)
            ps = (
                (float(ts[sp[0][1]]), float(ts[sp[0][2] - 1]) + 1) if sp else (0.0, dur)
            )
            if ch == "learned":
                x, center = boundary_inputs(cv, ts)
                a, b = np.clip(center + dur * (x @ coef), 0, dur)
                pred = (a, b) if b > a else ps
                add("ridge r1@0.5", float(best_iou(pred, gt) >= 0.5))
                add("ridge c@1", centre_in(pred, gt))
            pl = window(cv, ts, L_prior)
            ol = window(cv, ts, g_main[1] - g_main[0])
            lo, hi = float(np.min(cv)), float(np.max(cv))
            ot = max(
                (grown(cv, ts, lo + q * (hi - lo)) for q in np.linspace(0.0, 1.0, 41)),
                key=lambda s: best_iou(s, gt),
            )
            p = float(ts[int(np.argmax(cv))]) + 0.5
            half = (g_main[1] - g_main[0]) / 2
            oa = (max(0.0, p - half), p + half)
            for dec, s in (("peak-span", ps), ("prior-length", pl), ("oracle-length", ol),
                           ("oracle-threshold", ot), ("oracle-anchor", oa)):  # fmt: skip
                add(f"{dec} iou", best_iou(s, gt))
                add(f"{dec} r1@0.5", float(best_iou(s, gt) >= 0.5))
                add(f"{dec} c@1", centre_in(s, gt))
            add("auroc", auroc(cv, inside))
            if n_in:
                top = np.argsort(-cv)[:n_in]
                add("prec@gt", float(inside[top].mean()))
            add("gt frac of video", n_in / len(ts))
    return {
        "n": len(exs),
        "prior_length": {"kind": kind, "value": prior},
        "channels": {
            ch: {k: (float(np.mean(v)), len(v)) for k, v in r.items()}
            for ch, r in rows.items()
        },
    }


def main() -> None:
    m = tempo.Tempo.load("qc_loc")
    out = {}
    for name, files in SETS.items():
        out[name] = analyse(name, load(files), m)
        print(f"\n{name} n={out[name]['n']} prior={out[name]['prior_length']}")
        for ch, r in out[name]["channels"].items():
            cols = ["auroc", "prec@gt"] + [
                f"{d} {k}"
                for d in ("peak-span", "prior-length", "oracle-length", "oracle-threshold", "oracle-anchor")
                for k in ("r1@0.5", "c@1")
            ]  # fmt: skip
            print(f"  {ch:<8} n={r['auroc'][1]:<4} " + " ".join(
                f"{c.replace('oracle-', 'o-')}={r[c][0]:.3f}" for c in cols if c in r))  # fmt: skip
    dest = ROOT / "eval/results/phase3/boundary_oracle.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
