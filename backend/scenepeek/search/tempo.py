"""Temporal grounding model: per-second evidence -> per-second relevance logit (numpy forward).

Learned: a low-rank bilinear visual similarity (P), three dilated temporal convolutions, and
query-conditioned FiLM over the hidden channels, so the query decides how much each kind of
evidence (frames, transcript, on-screen text) counts. Algorithmic: span decoding stays the
peak-span rule in search/localize.py, applied to the logit curve.

Trained by scripts/phase2_train_tempo.py (torch); served here without torch. The numpy forward is
pinned to the torch module by tests/test_tempo.py. Weights: models/tempo/<version>.npz.
"""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from scenepeek.search import evidence

WEIGHTS_DIR = Path(__file__).resolve().parents[2] / "models" / "tempo"
KEYS = ("P", "W1", "b1", "W2", "b2", "W3", "b3", "W4", "b4", "Fw", "Fb")


def _gelu(x: np.ndarray) -> np.ndarray:
    return 0.5 * x * (1.0 + np.tanh(0.7978845608028654 * (x + 0.044715 * x**3)))


def conv1d(x: np.ndarray, w: np.ndarray, b: np.ndarray, dil: int = 1) -> np.ndarray:
    """x (T, Cin), w (Cout, Cin, K) 'same' zero padding -> (T, Cout)."""
    k = w.shape[2]
    pad = dil * (k - 1) // 2
    xp = np.pad(x, ((pad, pad), (0, 0)))
    T = x.shape[0]
    out = np.zeros((T, w.shape[0]), dtype=np.float32)
    for j in range(k):
        out += xp[j * dil : j * dil + T] @ w[:, :, j].T
    return out + b


class Tempo:
    def __init__(self, weights: dict[str, np.ndarray], meta: dict):
        self.w = {k: weights[k].astype(np.float32) for k in KEYS}
        self.meta = meta
        self.k = self.w["P"].shape[0]

    @classmethod
    def load(cls, version: str) -> "Tempo":
        return _load(version)

    def proj_vectors(self, q_sig: np.ndarray) -> np.ndarray:
        """(K, 768) vectors whose dot products with frame embeddings give the bilinear terms."""
        return self.w["P"] * q_sig[None, :]

    def query_vec(self, q_sig: np.ndarray, q_bge: np.ndarray | None) -> np.ndarray:
        qb = q_bge if q_bge is not None else np.zeros(self.meta["bge_dim"], dtype=np.float32)
        return np.concatenate([q_sig, qb]).astype(np.float32)

    def forward(self, x: np.ndarray, qvec: np.ndarray) -> np.ndarray:
        """x (T, F) from evidence.features; qvec from query_vec -> (T,) logits."""
        w = self.w
        h1 = _gelu(conv1d(x, w["W1"], w["b1"], 1))
        h2 = _gelu(conv1d(h1, w["W2"], w["b2"], 2)) + h1
        film = qvec @ w["Fw"].T + w["Fb"]
        hdim = h2.shape[1]
        h2 = h2 * (1.0 + film[:hdim]) + film[hdim:]
        h3 = _gelu(conv1d(h2, w["W3"], w["b3"], 4)) + h2
        return conv1d(h3, w["W4"], w["b4"], 1)[:, 0]

    def curve(self, visual: np.ndarray, proj: np.ndarray, seg: dict, q_sig, q_bge) -> np.ndarray:
        return self.forward(evidence.features(visual, proj, seg), self.query_vec(q_sig, q_bge))


TOPK = 5


def video_score(logit: np.ndarray) -> float:
    """A video's relevance to the query: mean of its TOPK highest per-second logits (trained with
    a listwise loss against hard-negative videos, so comparable across videos)."""
    return float(np.sort(logit)[-TOPK:].mean()) if len(logit) else float("-inf")


@lru_cache(maxsize=4)
def _load(version: str) -> Tempo:
    path = WEIGHTS_DIR / f"{version}.npz"
    z = np.load(path)
    meta = json.loads(str(z["meta"]))
    return Tempo({k: z[k] for k in KEYS}, meta)


def save(path: Path, weights: dict[str, np.ndarray], meta: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, meta=json.dumps(meta), **{k: weights[k].astype(np.float32) for k in KEYS})
