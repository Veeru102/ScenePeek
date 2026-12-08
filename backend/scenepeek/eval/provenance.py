"""What an evaluation number depends on, recorded so two numbers can be compared only when the
comparison means something.

A report's metrics are a function of: the queries and labels (dataset fingerprint), the indexed
content they are searched against (index fingerprint), the code and its runtime (git state, library
versions, Postgres/pgvector), the effective ranking-relevant settings (the LLM rewriter's live state
included) and the metric definitions (metric version). `compare` refuses pairs that differ in the
dataset, the index or the metric definitions; a code difference is allowed but labelled as the
treatment."""

import hashlib
import json
import platform
import subprocess
from importlib import metadata
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

# 1: non-interpolated AP (reports up to and including the 2026-09 runs)
# 2: AP / R1 identical to the official QVHighlights evaluation (tests/test_metrics_official.py)
METRIC_VERSION = 2

REPO = Path(__file__).resolve().parents[3]


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return ""


def git_state() -> dict:
    sha = _git("rev-parse", "HEAD").strip() or None
    # tracked changes only: untracked scratch files do not change what ran
    diff = _git("diff", "HEAD", "--", "backend/scenepeek", "backend/alembic", "eval/experiments")
    return {
        "sha": sha,
        "short": sha[:7] if sha else None,
        "dirty": bool(diff.strip()),
        "diff_sha256": hashlib.sha256(diff.encode()).hexdigest()[:16] if diff.strip() else None,
    }


def runtime() -> dict:
    pkgs = {}
    for p in ("torch", "transformers", "sentence-transformers", "numpy", "faster-whisper", "sqlalchemy"):
        try:
            pkgs[p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            pkgs[p] = None
    try:
        from scenepeek.ml.registry import device

        dev = device()
    except Exception:
        dev = None
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "device": dev,
        "packages": pkgs,
    }


def database(s: Session) -> dict:
    return {
        "postgres": s.execute(text("SHOW server_version")).scalar(),
        "pgvector": s.execute(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")).scalar(),
    }


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


def dataset_fingerprint(queries: list) -> str:
    """Queries + labels as evaluated (after subsetting and dropping unindexed videos)."""
    return _digest(
        sorted((q.key, q.text, q.video_key, [(r.start_s, r.end_s) for r in q.relevant]) for q in queries)
    )


def index_fingerprint(s: Session, video_ids: list, key_of: dict[str, str]) -> dict:
    """The searchable content the queries ran against: every segment's bounds and models, frame and
    OCR counts, per video (keyed by dataset external id, so a rebuilt-but-identical index matches)."""
    rows = s.execute(
        text(
            """
            SELECT s.video_id::text, s.start_s, s.end_s, s.embedding_model, s.ocr_text <> '' AS has_ocr,
                   (SELECT count(*) FROM frames f WHERE f.segment_id = s.id) AS n_frames
            FROM segments s WHERE s.video_id = ANY(:v) ORDER BY 1, 2
            """
        ),
        {"v": list(video_ids)},
    ).all()
    per_video: dict[str, list] = {}
    for vid, a, b, model, has_ocr, nf in rows:
        per_video.setdefault(key_of.get(vid, vid), []).append((round(a, 2), round(b, 2), model, has_ocr, nf))
    return {
        "sha256": _digest(sorted(per_video.items())),
        "videos": len(per_video),
        "segments": len(rows),
        "frames": sum(r[5] for r in rows),
        "segments_with_ocr": sum(1 for r in rows if r[4]),
    }


def collect(s: Session, queries: list, video_ids: list, key_of: dict[str, str], effective: dict) -> dict:
    return {
        "metric_version": METRIC_VERSION,
        "git": git_state(),
        "runtime": runtime(),
        "database": database(s),
        "dataset_fingerprint": dataset_fingerprint(queries),
        "index": index_fingerprint(s, video_ids, key_of),
        "effective": effective,
    }


# -- comparability ----------------------------------------------------------------------------------

MUST_MATCH_SPEC = ("dataset", "scope", "limit", "tolerance_s")


def comparability(base: dict, other: dict) -> tuple[list[str], list[str]]:
    """(errors, notes). Errors make a paired comparison meaningless; notes name what differs on
    purpose (the treatment) or might matter (runtime)."""
    errors: list[str] = []
    notes: list[str] = []
    pb, po = base.get("provenance"), other.get("provenance")
    if not pb or not po:
        legacy = [r["name"] for r, p in ((base, pb), (other, po)) if not p]
        errors.append(f"no provenance (legacy report): {', '.join(legacy)}")
        return errors, notes
    cb, co = base.get("config", {}), other.get("config", {})
    for k in MUST_MATCH_SPEC:
        if cb.get(k) != co.get(k):
            errors.append(f"{k} differs: {cb.get(k)} vs {co.get(k)}")
    if base.get("dataset") != other.get("dataset"):
        errors.append(f"dataset/split differs: {base.get('dataset')} vs {other.get('dataset')}")
    if pb["dataset_fingerprint"] != po["dataset_fingerprint"]:
        errors.append("evaluated queries/labels differ (dataset fingerprint)")
    if pb["index"]["sha256"] != po["index"]["sha256"]:
        errors.append(
            f"indexed content differs (index fingerprint): {pb['index']['segments']} vs "
            f"{po['index']['segments']} segments"
        )
    if pb["metric_version"] != po["metric_version"]:
        errors.append(f"metric definitions differ (v{pb['metric_version']} vs v{po['metric_version']})")
    if pb["git"]["sha"] != po["git"]["sha"]:
        notes.append(f"code differs: {pb['git']['short']} -> {po['git']['short']} (treated as the treatment)")
    for r, p in ((base, pb), (other, po)):
        if p["git"]["dirty"]:
            notes.append(f"{r['name']} ran from a dirty tree (diff {p['git']['diff_sha256']})")
    if pb["effective"] != po["effective"]:
        notes.append(f"effective settings differ: {pb['effective']} vs {po['effective']}")
    if pb["runtime"]["packages"] != po["runtime"]["packages"] or pb["database"] != po["database"]:
        notes.append("runtime versions differ")
    return errors, notes
