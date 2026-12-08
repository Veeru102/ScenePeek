"""Baselines run on the same queries/segments as system runs and through the same scorer."""

import pytest
from sqlalchemy.orm import Session

from scenepeek.eval import baselines
from scenepeek.eval import experiment as ex
from scenepeek.models import Segment, Video, VideoChunk
from tests.test_experiment import _setup_unit_dataset


def _segments(engine, ids):
    with Session(engine) as s:
        for key, vid in ids.items():
            v = s.get(Video, vid)
            v.duration_s = 120.0
            c = VideoChunk(video_id=vid, index=0, start_s=0, end_s=120, status="done")
            s.add(c)
            s.flush()
            for i in range(12):  # 10 s grid
                words = "first thing said here" if (key == "v1" and i == 1) else f"filler words {i}"
                s.add(
                    Segment(
                        video_id=vid,
                        chunk_id=c.id,
                        index=i,
                        start_s=i * 10.0,
                        end_s=i * 10.0 + 10,
                        text=words,
                    )
                )
        s.commit()


def test_baselines_are_ordered_sensibly_and_comparable(engine, tmp_path, monkeypatch):
    ids = _setup_unit_dataset(engine, tmp_path, monkeypatch)
    _segments(engine, ids)
    spec = ex.ExperimentSpec(name="unit", dataset="unit_yaml", scope="video")
    out = {r["baseline"]: r for r in baselines.run(spec, reports_dir=tmp_path)}
    assert set(out) == set(baselines.BASELINES)
    o = {k: v["overall"] for k, v in out.items()}
    # q1's GT is exactly segment [10, 20]: oracle puts it first; BM25 finds it by its words
    assert o["oracle_segment"]["r1@0.5"] == 1.0 and o["oracle_segment"]["mrr"] == 1.0
    q1 = {k: next(q for q in v["queries"] if q["id"] == "q1") for k, v in out.items()}
    assert q1["bm25"]["r1@0.7"] == 1.0
    assert 0 < o["random"]["mrr"] < o["oracle_segment"]["mrr"]
    assert o["whole_clip"]["r1@0.5"] == 0.0  # a 10 s moment in a 120 s clip
    # random is an expectation over permutations: deterministic per query
    again = baselines.run(spec, ("random",), reports_dir=tmp_path)[0]["overall"]
    assert again["mrr"] == pytest.approx(o["random"]["mrr"])
    from scenepeek.eval.report import check_comparable

    assert not [n for n in check_comparable([out["random"], out["bm25"]]) if "NOT" in n]


def test_bm25_prefers_rare_matching_terms():
    bm = baselines.BM25([["gradient", "descent"], ["the", "gradient"], ["cats"]])
    q = ["gradient", "descent"]
    assert bm.score(q, 0) > bm.score(q, 1) > bm.score(q, 2) == 0.0
