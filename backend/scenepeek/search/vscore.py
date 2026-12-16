"""Video-level relevance over a query's candidate videos: features and the learned scorer.

Per (query, candidate video): statistics of the visual similarity curve, of the temporal grounding
model's logit curve, and of the transcript / OCR curves (with masks), plus where the first-stage
lanes ranked the video. Features are made relative to the best candidate of the same query (so a
score means "how far from the best candidate", whatever the query's overall similarity level),
then scored linearly (trained listwise by scripts/phase2_train_vscore.py). Optionally the weights
are query-dependent: w + U @ z, where z describes how much each modality separates this query's
candidates (the spread of its best-candidate statistic), so e.g. transcript evidence counts more
when it singles out one video.

Weights: models/vscore/<version>.npz (w, mu, sd, meta).
"""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

WEIGHTS_DIR = Path(__file__).resolve().parents[2] / "models" / "vscore"
EVIDENCE = (
    "vis_max", "vis_top5", "vis_mean", "tempo_max", "tempo_top5", "tempo_contrast",
    "text_max", "lex_max", "ocr_max", "mask_text", "mask_ocr", "log_len",
)  # fmt: skip
RANKS = ("rr_default", "in_default", "rr_dense", "in_dense")
NAMES = EVIDENCE + RANKS
RELATIVE = frozenset(EVIDENCE[:9])  # curve statistics: relative to the query's best candidate
TEMPO = ("tempo_max", "tempo_top5", "tempo_contrast")  # read the temporal model's logit curve


def _top(x: np.ndarray, k: int) -> float:
    return float(np.sort(x)[-k:].mean()) if len(x) else 0.0


def evidence(vis: np.ndarray, logit: np.ndarray, seg: dict) -> np.ndarray:
    c, m = seg["curves"], seg["masks"]
    return np.array(
        [
            float(vis.max()), _top(vis, 5), float(vis.mean()),
            float(logit.max()), _top(logit, 5), float(logit.max() - logit.mean()),
            float(c["text"].max()) if m["text"] else 0.0, float(c["lexical"].max()), float(c["ocr"].max()),
            m["text"], m["ocr"], float(np.log1p(len(vis))),
        ],
        dtype=np.float32,
    )  # fmt: skip


def ranks(rank_default: int | None, rank_dense: int | None) -> np.ndarray:
    """0-based ranks of the video in the default fused order / the dense lane (None = absent)."""

    def rr(r):
        return (1.0 / (1.0 + r), 1.0) if r is not None else (0.0, 0.0)

    return np.array([*rr(rank_default), *rr(rank_dense)], dtype=np.float32)


def relative(X: np.ndarray) -> np.ndarray:
    """(n_candidates, len(NAMES)) -> same, curve statistics minus the query's best candidate.
    Candidates without evidence (NaN rows) get the worst observed value."""
    X = X.copy()
    for j, name in enumerate(NAMES):
        col = X[:, j]
        ok = ~np.isnan(col)
        if not ok.any():
            X[:, j] = 0.0
            continue
        col[~ok] = col[ok].min()
        if name in RELATIVE:
            col -= col.max()
        X[:, j] = col
    return X


CONTEXT = ("spread_vis", "spread_text", "spread_lex", "spread_ocr", "frac_text", "frac_ocr")
_SPREAD = ("vis_max", "text_max", "lex_max", "ocr_max")


def context(X: np.ndarray) -> np.ndarray:
    """Query-level description of the candidate set (raw features, before `relative`): for each
    modality, best minus median candidate; and the share of candidates with transcript / OCR."""
    z = []
    for name in _SPREAD:
        col = X[:, NAMES.index(name)]
        col = col[~np.isnan(col)]
        z.append(float(col.max() - np.median(col)) if len(col) else 0.0)
    for name in ("mask_text", "mask_ocr"):
        col = X[:, NAMES.index(name)]
        z.append(float(np.nan_to_num(col).mean()))
    return np.array(z, dtype=np.float32)


class Scorer:
    def __init__(self, w, mu, sd, meta: dict, U=None, zmu=None, zsd=None):
        self.w, self.mu, self.sd, self.meta = w, mu, sd, meta
        self.U, self.zmu, self.zsd = U, zmu, zsd

    def uses(self, names) -> bool:
        """Whether any of these features can change the score (nonzero weight or gate row)."""
        idx = [NAMES.index(n) for n in names]
        return bool(np.any(self.w[idx] != 0) or (self.U is not None and np.any(self.U[idx] != 0)))

    def weights(self, X: np.ndarray) -> np.ndarray:
        if self.U is None:
            return self.w
        return self.w + self.U @ ((context(X) - self.zmu) / self.zsd)

    def score(self, X: np.ndarray) -> np.ndarray:
        return ((relative(X) - self.mu) / self.sd) @ self.weights(X)


@lru_cache(maxsize=4)
def load(version: str) -> Scorer:
    """A trained scorer, or "feature:<name>": rank by that one feature (a simple baseline)."""
    if version.startswith("feature:"):
        w = np.array([n == version.split(":", 1)[1] for n in NAMES], dtype=np.float32)
        if not w.any():
            raise ValueError(f"unknown feature {version}")
        d = len(NAMES)
        return Scorer(w, np.zeros(d, np.float32), np.ones(d, np.float32), {"version": version})
    z = np.load(WEIGHTS_DIR / f"{version}.npz")
    gate = (z["U"], z["zmu"], z["zsd"]) if "U" in z else (None, None, None)
    return Scorer(z["w"], z["mu"], z["sd"], json.loads(str(z["meta"])), *gate)


def save(version: str, w, mu, sd, meta: dict, U=None, zmu=None, zsd=None) -> None:
    WEIGHTS_DIR.mkdir(parents=True, exist_ok=True)
    gate = {"U": U, "zmu": zmu, "zsd": zsd} if U is not None else {}
    np.savez(WEIGHTS_DIR / f"{version}.npz", w=w, mu=mu, sd=sd, meta=json.dumps(meta), **gate)
