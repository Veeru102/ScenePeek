"""Within-video localisation from per-second evidence curves.

Given a candidate video and a query, build the per-second similarity curve (SigLIP frames, plus
optional extra evidence curves), then grow spans around its peaks:

    smooth (Gaussian, sigma = 1 s) -> every local maximum p -> extend while the smoothed curve stays
    >= peak - delta * (peak - median) -> rank spans by mean inside minus mean outside -> NMS.

This is the method of scripts/phase1_dense_siglip.py (`peak-span`), kept numerically identical so
the dev/held-out numbers measured there are the numbers of the integrated system.
"""

from dataclasses import dataclass

import numpy as np

_KERNEL = np.exp(-0.5 * (np.arange(-3, 4) / 1.0) ** 2)
_KERNEL = _KERNEL / _KERNEL.sum()


@dataclass(frozen=True)
class Span:
    start_s: float
    end_s: float
    score: float  # inside-outside contrast of the raw curve


def contrast(sim: np.ndarray, a: int, b: int) -> float:
    inside = sim[a:b]
    outside = np.concatenate([sim[:a], sim[b:]])
    return float(inside.mean() - (outside.mean() if outside.size else 0.0))


def _iou(x: tuple[int, int], y: tuple[int, int]) -> float:
    inter = max(0, min(x[1], y[1]) - max(x[0], y[0]))
    return inter / ((x[1] - x[0]) + (y[1] - y[0]) - inter)


def nms(cands: list[tuple[float, int, int]], k: int = 10, thr: float = 0.7) -> list[tuple[float, int, int]]:
    kept: list[tuple[float, int, int]] = []
    for c in sorted(cands, reverse=True):
        if all(_iou((c[1], c[2]), (x[1], x[2])) < thr for x in kept):
            kept.append(c)
        if len(kept) == k:
            break
    return kept


def _smooth(sim: np.ndarray) -> np.ndarray:
    # mode="same" uses the longer input length. Crop the full convolution to the clock.
    pad = len(_KERNEL) // 2
    return np.convolve(sim, _KERNEL, mode="full")[pad : pad + sim.size]


def peak_spans(sim: np.ndarray, delta: float = 0.5, k: int = 10) -> list[tuple[float, int, int]]:
    """[(contrast, a, b)] in index units (b exclusive), best first."""
    if sim.size == 0:
        return []
    s = _smooth(sim)
    med = float(np.median(s))
    n = len(s)
    peaks = [i for i in range(n) if s[i] >= s[max(0, i - 1)] and s[i] >= s[min(n - 1, i + 1)]]
    cands = []
    for p in peaks:
        thr = s[p] - delta * (s[p] - med)
        a = p
        while a > 0 and s[a - 1] >= thr:
            a -= 1
        b = p + 1
        while b < n and s[b] >= thr:
            b += 1
        cands.append((contrast(sim, a, b), a, b))
    return nms(cands, k)


def zscore(x: np.ndarray) -> np.ndarray:
    sd = float(x.std())
    return (x - x.mean()) / sd if sd > 1e-9 else np.zeros_like(x)


def sharpness(c: np.ndarray) -> float:
    """How much one moment stands out: (smoothed peak - median) / std. A transcript that matches
    the query in one place scores high; an unrelated one (most QVHighlights vlogs) stays flat."""
    s = _smooth(c)
    sd = float(c.std())
    return float((s.max() - np.median(s)) / sd) if sd > 1e-9 else 0.0


def localize(
    ts: np.ndarray,
    curves: dict[str, np.ndarray],
    weights: dict[str, float],
    delta: float,
    k: int,
    step: float = 1.0,
    gate: str = "none",
) -> list[Span]:
    """Spans for one video. `curves` are per-second evidence aligned with `ts` (seconds, ascending).
    One curve with weight 1 is used raw (the measured method); several are z-scored and mixed.
    gate="sharpest" keeps only the curve whose peak stands out most (evidence selection, no weights)."""
    active = {m: c for m, c in curves.items() if weights.get(m, 0.0) > 0 and c.size == ts.size}
    if not active or ts.size == 0:
        return []
    if gate == "sharpest" and len(active) > 1:
        best = max(active, key=lambda m: sharpness(active[m]))
        active = {best: active[best]}
    if len(active) == 1:
        sim = next(iter(active.values()))
    else:
        sim = sum(weights[m] * zscore(c) for m, c in active.items())
    return [
        Span(float(ts[a]), float(ts[b - 1] + step), score)
        for score, a, b in peak_spans(np.asarray(sim), delta, k)
    ]
