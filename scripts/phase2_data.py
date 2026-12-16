"""Phase 2 training / evaluation examples for the temporal grounding model.

An example is one (query, video) pair with everything the model sees and its ground truth:
    F (T, 768) float16 per-second SigLIP frames, ts (T,), segs (list of segment dicts or None),
    q_sig (768,), q_bge (384,), gt [(start, end)], group (split unit: source video), dataset.

Sources
    qvh_features   QVHighlights train clips from data/features/qvh_train (frames only, no segments)
    library(spec)  any experiment spec's queries over library videos (dense_frames + segments):
                   indexed QVH train clips, dev clips, chapter videos

Cached as data/features/examples/<name>.pkl.
"""

import json
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import numpy as np
from scenepeek.datasets.qvhighlights import parse_vid
from scenepeek.eval import experiment as ex
from scenepeek.ml import siglip, text_embed
from sqlalchemy import text

CACHE = ROOT / "data/features/examples"


def corpus_evidence(s, vids, key, batch: int = 25) -> dict:
    """Frames and segments of every corpus video, fetched 25 videos per query: one query for all
    of them returned ~1 GB of text and took the Docker VM down twice (2026-12-08)."""
    out: dict[str, dict] = {}
    for i in range(0, len(vids), batch):
        _evidence_batch(s, vids[i : i + batch], key, out)
    for d in out.values():
        d["ts"] = np.asarray(d["ts"], dtype=np.float64)
        d["F"] = np.stack(d["F"]) if d["F"] else np.zeros((0, 768), dtype=np.float16)
    return out


def _evidence_batch(s, vids, key, out: dict) -> None:
    for vid, t, emb in s.execute(
        text("SELECT video_id, t_s, embedding::text FROM dense_frames WHERE video_id = ANY(:v) ORDER BY video_id, t_s"),
        {"v": vids},
    ):  # fmt: skip
        d = out.setdefault(key[str(vid)], {"ts": [], "F": [], "segs": []})
        d["ts"].append(t)
        d["F"].append(np.array(json.loads(emb), dtype=np.float16))
    for vid, a, b, txt, ocr, emb in s.execute(
        text("SELECT video_id, start_s, end_s, text, ocr_text, text_embedding::text FROM segments "
             "WHERE video_id = ANY(:v) ORDER BY video_id, start_s"),
        {"v": vids},
    ):  # fmt: skip
        d = out.setdefault(key[str(vid)], {"ts": [], "F": [], "segs": []})
        d["segs"].append({"start_s": a, "end_s": b, "text": txt or "", "ocr_text": ocr or "",
                          "text_embedding": np.array(json.loads(emb), dtype=np.float32) if emb else None})  # fmt: skip


def _yt(clip: str) -> str:
    """Source YouTube video of a QVHighlights clip (ytid_start_end); other keys are their own."""
    try:
        return parse_vid(clip)[0]
    except (ValueError, IndexError):
        return clip


def _embed_queries(texts: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """Exactly what serving encodes: SigLIP of the plan's visual query, bge of its speech query."""
    from scenepeek.search.planner import plan
    from scenepeek.search.service import SearchOptions

    cfg = SearchOptions(config=None).resolve()
    plans = [plan(t, None, cfg) for t in texts]
    sig = np.stack([siglip.embed_text(p.visual_q) for p in plans]).astype(np.float32)
    bge = np.stack([text_embed.embed_query(p.speech_q) for p in plans]).astype(
        np.float32
    )
    return sig, bge


def qvh_features(name: str = "qvh_train_features") -> list[dict]:
    feat = ROOT / "data/features/qvh_train_480"
    have = {p.stem for p in feat.glob("*.npy")}
    path = CACHE / f"{name}_{len(have)}.pkl"  # extraction may still be adding clips
    if path.exists():
        return pickle.loads(path.read_bytes())
    with open(ROOT / "data/qvhighlights/highlight_train_release.jsonl") as f:
        rows = [json.loads(x) for x in f]
    rows = [r for r in rows if r["vid"] in have]
    sig, bge = _embed_queries([r["query"] for r in rows])
    out, frames = [], {}
    for r, qs, qb in zip(rows, sig, bge, strict=True):
        F = frames.setdefault(r["vid"], np.load(feat / f"{r['vid']}.npy"))
        out.append({
            "qid": str(r["qid"]), "video": r["vid"], "text": r["query"], "F": F,
            "ts": np.arange(len(F), dtype=np.float64), "segs": None, "q_sig": qs, "q_bge": qb,
            "gt": [(float(a), float(b)) for a, b in r["relevant_windows"]],
            "group": _yt(r["vid"]), "dataset": "qvhighlights",
        })  # fmt: skip
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pickle.dumps(out, protocol=5))
    return out


def library(
    spec_path: str, name: str | None = None, unseal: bool = False
) -> list[dict]:
    spec = ex.ExperimentSpec.from_yaml(ROOT / spec_path)
    ex.check_role(spec, unseal)
    path = CACHE / f"{name or spec.name}.pkl"
    if path.exists():
        return pickle.loads(path.read_bytes())
    with ex._sync_session() as s:
        qs, vids, _ = ex.load_queries(s, spec)
        ev = corpus_evidence(s, vids, {str(v): v for v in vids})
    qs = [q for q in qs if q.video_id in ev and len(ev[q.video_id]["ts"])]
    sig, bge = _embed_queries([q.text for q in qs])
    out = []
    for q, qsig, qbge in zip(qs, sig, bge, strict=True):
        e = ev[q.video_id]
        out.append({
            "qid": q.key, "video": q.video_key, "text": q.text, "F": e["F"],
            "ts": e["ts"], "segs": e["segs"],
            "q_sig": qsig, "q_bge": qbge, "gt": [(r.start_s, r.end_s) for r in q.relevant],
            "group": _yt(q.video_key) if spec.dataset == "qvhighlights" else q.video_key, "dataset": spec.dataset, "modality": q.modality,
        })  # fmt: skip
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pickle.dumps(out, protocol=5))
    return out
