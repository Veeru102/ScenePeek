"""Model-free reference points, computed on the same queries and the same indexed segments as a
system run, and scored by the same code (experiment.score_ranking). Without them a number like
"MRR 0.83" has no meaning: on 150 s QVHighlights clips a random ranking of segments already scores
MRR ~0.58 under the ±3 s overlap metric.

- random          expected metrics of a uniformly random ranking of the candidate segments
                  (mean over 200 seeded permutations per query)
- whole_clip      predict the entire clip (video scope only): the trivial localisation baseline
- oracle_segment  candidates ranked by IoU with the ground truth: the ceiling of *any* ranking of
                  the indexed segments, i.e. what segmentation alone allows
- bm25            Okapi BM25 (k1=1.2, b=0.75) over transcript + OCR of the candidate segments
"""

import json
import math
import random
import re
import statistics
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import text

from scenepeek.eval import experiment as ex
from scenepeek.eval import provenance
from scenepeek.eval.experiment import ExperimentSpec, aggregate, load_queries, query_fields, score_ranking
from scenepeek.eval.metrics import Range, iou, overlaps

BASELINES = ("random", "whole_clip", "oracle_segment", "bm25")
RANDOM_PERMUTATIONS = 200
_TOKEN = re.compile(r"[a-z0-9]+")


def _stopwords() -> set[str]:
    from scenepeek.search.planner import _STOP

    return set(_STOP)


def tokenize(s: str, stop: set[str]) -> list[str]:
    return [t for t in _TOKEN.findall(s.lower()) if t not in stop and len(t) > 1]


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.2, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(d) for d in docs]
        self.len = [len(d) for d in docs]
        self.avg = (sum(self.len) / len(docs)) if docs else 0.0
        df = Counter(t for d in self.tf for t in d)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def score(self, q: list[str], i: int) -> float:
        tf, dl, s = self.tf[i], self.len[i], 0.0
        for t in q:
            f = tf.get(t)
            if f:
                s += (
                    self.idf[t]
                    * f
                    * (self.k1 + 1)
                    / (f + self.k1 * (1 - self.b + self.b * dl / (self.avg or 1)))
                )
        return s


def _segments(s, vids, key_of) -> dict[str, list[dict]]:
    rows = s.execute(
        text(
            "SELECT video_id::text, start_s, end_s, text, ocr_text FROM segments "
            "WHERE video_id = ANY(:v) ORDER BY video_id, start_s"
        ),
        {"v": list(vids)},
    ).all()
    by_video: dict[str, list[dict]] = {}
    for vid, a, b, t, o in rows:
        key = key_of.get(vid, vid)
        by_video.setdefault(key, []).append({"video": key, "start_s": a, "end_s": b, "text": f"{t} {o}"})
    return by_video


def _durations(s, vids, key_of) -> dict[str, float]:
    rows = s.execute(
        text("SELECT id::text, duration_s FROM videos WHERE id = ANY(:v)"), {"v": list(vids)}
    ).all()
    return {key_of.get(v, v): float(d or 0.0) for v, d in rows}


def _rng(seed: str) -> random.Random:
    return random.Random(seed)


def _mean_rows(rows: list[dict]) -> dict:
    out = {}
    for k, v in rows[0].items():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and k != "first_hit_rank":
            out[k] = statistics.mean(r[k] for r in rows)
    out["first_hit_rank"] = None
    out["top"] = []
    return out


def rank(name: str, q, cands: list[dict], limit: int, tol: float, duration: float, bm25: BM25 | None, stop):
    """Metrics dict for one query under one baseline (None if the baseline does not apply)."""
    as_range = [Range(c["video"], c["start_s"], c["end_s"]) for c in cands]
    if name == "random":
        rng = _rng(f"random:{q.key}")
        runs = []
        for _ in range(RANDOM_PERMUTATIONS):
            perm = as_range[:]
            rng.shuffle(perm)
            runs.append(score_ranking(perm[:limit], q.relevant, tol))
        return _mean_rows(runs)
    if name == "whole_clip":
        return score_ranking([Range(q.video_key, 0.0, duration)], q.relevant, tol) if duration else None
    if name == "oracle_segment":

        def key(r: Range):
            best = max((iou(r, g) for g in q.relevant), default=0.0)
            return (best, any(overlaps(r, g, tol) for g in q.relevant))

        return score_ranking(sorted(as_range, key=key, reverse=True)[:limit], q.relevant, tol)
    if name == "bm25":
        qt = tokenize(q.text, stop)
        order = sorted(
            range(len(cands)), key=lambda i: (-bm25.score(qt, cands[i]["_i"]), cands[i]["start_s"])
        )
        return score_ranking([as_range[i] for i in order[:limit]], q.relevant, tol)
    raise KeyError(name)


def run(
    spec: ExperimentSpec, names=BASELINES, reports_dir: Path | None = None, unseal: bool = False
) -> list[dict]:
    ex.check_role(spec, unseal)
    stop = _stopwords()
    with ex._sync_session() as s:
        qs, vids, _ = load_queries(s, spec)
        if spec.scope == "corpus" and spec.corpus:
            vids = ex.resolve_corpus(s, spec, vids)
        key_of = ex._key_of(vids)
        segs = _segments(s, vids, key_of)
        durations = _durations(s, vids, key_of)
        prov_base = provenance.collect(s, qs, vids, key_of, {})
    corpus = [seg for v in sorted(segs) for seg in segs[v]]
    for i, seg in enumerate(corpus):
        seg["_i"] = i
    bm25 = BM25([tokenize(c["text"], stop) for c in corpus])
    reports = []
    for name in names:
        rows = []
        for q in qs:
            cands = segs.get(q.video_key, []) if spec.scope == "video" else corpus
            if name == "whole_clip" and spec.scope != "video":
                break
            m = rank(
                name, q, cands, spec.limit, spec.tolerance_s, durations.get(q.video_key, 0.0), bm25, stop
            )
            if m is None:
                continue
            rows.append({**query_fields(q), "latency_ms": 0.0, "lanes_run": [], "plan_source": "n/a", **m})
        if not rows:
            continue
        report = {
            "name": f"{spec.name}__{name}",
            "baseline": name,
            "config": {**asdict(spec), "baseline": name},
            "dataset": f"{spec.dataset}/{spec.split}",
            "scope": spec.scope,
            "role": spec.role,
            "ran_at": datetime.now(UTC).isoformat(),
            "provenance": {**prov_base, "effective": {"baseline": name}},
            "overall": aggregate(rows),
            "by_modality": {
                g: aggregate([r for r in rows if r[spec.group_by] == g])
                for g in sorted({r[spec.group_by] for r in rows})
            },
            "queries": rows,
        }
        out = (reports_dir or Path("../eval/reports")) / f"{report['name']}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2))
        reports.append(report)
    return reports
