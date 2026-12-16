"""Per-second evidence curves for one video: the inputs of the temporal grounding model.

Shared by training (scripts/phase2_*.py) and serving (search/service.py) so the two can never
drift. All curves are aligned with `ts` (seconds, ascending, ~1 fps).

    visual   cosine(SigLIP frame, SigLIP query)                       always present
    proj_k   frame . (P_k * query): a learned low-rank bilinear term  always present (from SQL)
    text     cosine(bge segment embedding, bge query) painted         needs a transcript
    lexical  share of query content words in the segment transcript   needs a transcript
    ocr      share of query content words in the segment's OCR text   needs OCR text

A missing modality is all-zero with its mask 0, never a guessed value.
"""

import re
from functools import lru_cache

import numpy as np

CHANNELS = ("visual", "text", "lexical", "ocr")
_WORD = re.compile(r"[a-z0-9]+")
STOP = frozenset(
    "a an the of to in on at for and or but is are was were be been being it its this that these those "
    "with from by as into about over after before during under between out up down off than then there "
    "here when where what which who whom how why all any both each few more most other some such no nor "
    "not only own same so too very can will just do does did doing have has had having i me my we our "
    "you your he him his she her they them their s t".split()
)


def stem(w: str) -> str:
    for suf in ("ing", "ies", "es", "ed", "ly", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


@lru_cache(maxsize=1 << 16)  # segment texts repeat across queries; tokenising them dominated
def terms(text: str) -> frozenset[str]:
    return frozenset(stem(w) for w in _WORD.findall((text or "").lower()) if w not in STOP and len(w) > 1)


def overlap(q: frozenset[str], text: str) -> float:
    """Share of the query's content words that occur in `text` (0..1)."""
    if not q or not text:
        return 0.0
    return len(q & terms(text)) / len(q)


def paint(ts: np.ndarray, spans: list[tuple[float, float, float]], fill: float = 0.0) -> np.ndarray:
    """Per-second curve from segment-level values: each second takes the max over the segments
    that contain it; seconds no segment covers get `fill`."""
    out = np.full(ts.shape, -np.inf, dtype=np.float32)
    for a, b, v in spans:
        m = (ts >= a) & (ts < b)
        out[m] = np.maximum(out[m], v)
    out[np.isinf(out)] = fill
    return out


def _text_sim(s: dict, q_bge: np.ndarray | None) -> float | None:
    """bge cosine of a segment's transcript with the query: precomputed (serving, in SQL) or from
    the stored embedding (training)."""
    if s.get("text_sim") is not None:
        return float(s["text_sim"])
    if q_bge is not None and s.get("text_embedding") is not None:
        return float(np.dot(q_bge, s["text_embedding"]))
    return None


def segment_curves(ts: np.ndarray, segs: list[dict], q_text: str, q_bge: np.ndarray | None) -> dict:
    """text / lexical / ocr curves and masks from a video's segments.

    segs: dicts with start_s, end_s, text, ocr_text, and text_sim or text_embedding (unit-norm)."""
    qt = terms(q_text)
    out: dict[str, np.ndarray] = {}
    masks: dict[str, float] = {}
    has_text = any((s.get("text") or "").strip() for s in segs)
    has_ocr = any((s.get("ocr_text") or "").strip() for s in segs)
    vals = []
    for s in segs:
        sim = _text_sim(s, q_bge)
        if sim is not None and (s.get("text") or "").strip():
            vals.append((s["start_s"], s["end_s"], sim))
    out["text"] = paint(ts, vals) if vals else np.zeros_like(ts, dtype=np.float32)
    masks["text"] = 1.0 if vals else 0.0
    out["lexical"] = paint(ts, [(s["start_s"], s["end_s"], overlap(qt, s.get("text") or "")) for s in segs])
    masks["lexical"] = 1.0 if has_text and qt else 0.0
    out["ocr"] = paint(ts, [(s["start_s"], s["end_s"], overlap(qt, s.get("ocr_text") or "")) for s in segs])
    masks["ocr"] = 1.0 if has_ocr and qt else 0.0
    for c in ("text", "lexical", "ocr"):
        if masks[c] == 0.0:
            out[c] = np.zeros_like(ts, dtype=np.float32)
    return {"curves": out, "masks": masks}


def zscore(x: np.ndarray) -> np.ndarray:
    sd = float(x.std())
    return (x - float(x.mean())) / sd if sd > 1e-6 else np.zeros_like(x)


def features(visual: np.ndarray, proj: np.ndarray, seg: dict) -> np.ndarray:
    """(T, F) model input: for each channel its raw value and its within-video z-score, the
    projected visual terms, and the three modality masks (broadcast over time)."""
    cols = [visual, zscore(visual)]
    for c in ("text", "lexical", "ocr"):
        cols += [seg["curves"][c], zscore(seg["curves"][c])]
    m = np.array([seg["masks"]["text"], seg["masks"]["lexical"], seg["masks"]["ocr"]], dtype=np.float32)
    base = np.stack(cols, axis=1).astype(np.float32)
    return np.concatenate([base, proj.astype(np.float32), np.broadcast_to(m, (len(visual), 3))], axis=1)


N_BASE = 8  # raw + z for the four channels
N_MASK = 3
