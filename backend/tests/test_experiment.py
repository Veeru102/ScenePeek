"""Experiment runner: dataset -> per-query rows -> experiments/experiment_results + JSON report.
Search itself is faked (no ML); everything around it is real."""

import json
import uuid
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from scenepeek.datasets.importer import import_split
from scenepeek.datasets.local_yaml import LocalYaml
from scenepeek.eval import experiment as ex
from scenepeek.models import Experiment, ExperimentResult, Video
from scenepeek.search.dedup import Hit

YAML = """
videos:
- key: v1
  title: Video One
- key: v2
  title: Video Two
queries:
- id: q1
  text: first thing
  modality: speech
  relevant: [{video: v1, start_s: 10, end_s: 20}]
- id: q2
  text: second thing
  modality: visual
  relevant: [{video: v2, start_s: 100, end_s: 110}]
"""


def _fake_search(video_ids_by_key):
    async def search(s, query, opts):
        # q1 is answered at rank 1 with the exact span; q2 at rank 2
        v1, v2 = video_ids_by_key["v1"], video_ids_by_key["v2"]
        vid = SimpleNamespace(id=v1)
        vid2 = SimpleNamespace(id=v2)

        def hit(video, a, b):
            seg = SimpleNamespace(id=uuid.uuid4())
            return SimpleNamespace(
                video=video, segment=seg, start_s=a, end_s=b, score=0.5, signals={"text": 0.5}
            )

        if query == "first thing":
            hits = [hit(vid, 10.0, 20.0)]
        elif query == "second thing":
            hits = [hit(vid, 0.0, 10.0), hit(vid2, 98.0, 112.0)]
        else:
            hits = []
        lanes = {"text": [Hit(uuid.uuid4(), v2, 98.0, 112.0, 0.9)], "visual": []}
        return SimpleNamespace(
            hits=hits,
            lanes=lanes,
            lanes_run=["text", "visual"],
            plan=SimpleNamespace(cues=[], source="heuristic"),
            config=opts.config,
            timings_ms={"plan": 0.1, "candidates": 1.0},
        )

    return search


def _setup_unit_dataset(engine, tmp_path, monkeypatch):
    (tmp_path / "ds.yaml").write_text(YAML)
    adapter = LocalYaml("unit_yaml", "ds.yaml")
    monkeypatch.setitem(
        __import__("scenepeek.datasets.registry", fromlist=["ADAPTERS"]).ADAPTERS, "unit_yaml", adapter
    )
    with Session(engine) as s:
        ids = {}
        for key, title in (("v1", "Video One"), ("v2", "Video Two")):
            v = Video(title=title, original_key="k", status="ready")
            s.add(v)
            s.flush()
            ids[key] = v.id
        s.commit()
        import_split(s, adapter, tmp_path, "test")

    @asynccontextmanager
    async def _fake_session():
        yield None

    monkeypatch.setattr(ex, "_sync_session", lambda: Session(engine, expire_on_commit=False))
    monkeypatch.setattr(ex, "get_sessionmaker", lambda: _fake_session)
    monkeypatch.setattr(ex, "search", _fake_search(ids))

    return ids


def test_run_records_experiment_and_results(engine, tmp_path, monkeypatch):
    _setup_unit_dataset(engine, tmp_path, monkeypatch)
    spec = ex.ExperimentSpec(
        name="unit", dataset="unit_yaml", scope="dataset", search={"lanes": {"ocr": 0.0}}
    )
    report = ex.run(spec, output=str(tmp_path / "unit.json"))

    assert report["overall"]["n"] == 2
    assert report["overall"]["mrr"] == 0.75  # 1.0 and 0.5
    assert report["overall"]["r1@0.5"] == 0.5  # q1 exact at rank 1; q2 hit is rank 2
    assert report["overall"]["r5@0.5"] == 1.0  # IoU(98-112 vs 100-110) = 10/14 >= 0.5
    assert report["by_modality"]["visual"]["mrr"] == 0.5
    assert report["config"]["search_config"]["lanes"]["ocr"] == 0.0
    assert json.loads((tmp_path / "unit.json").read_text())["name"] == "unit"

    with Session(engine) as s:
        e = s.scalar(select(Experiment).where(Experiment.name == "unit"))
        assert e.status == "done" and e.n_queries == 2 and e.metrics["mrr"] == 0.75
        assert e.config["search"]["lanes"]["ocr"] == 0.0 and e.config["search"]["router"] == "heuristic"
        rows = list(s.scalars(select(ExperimentResult).where(ExperimentResult.experiment_id == e.id)))
        assert {r.query_key for r in rows} == {"q1", "q2"}
        assert all(r.dataset_query_id is not None for r in rows)
        assert rows[0].lanes["run"] == ["text", "visual"]
        assert e.config["provenance"] == report["provenance"]
        assert all("segment_id" in h and "score" in h for r in rows for h in r.hits)

    prov = report["provenance"]
    assert prov["metric_version"] == 2
    assert prov["effective"] == {"llm_enabled": False, "plan_sources": ["heuristic"]}
    assert prov["git"]["sha"] and len(prov["dataset_fingerprint"]) == 16 and prov["index"]["videos"] == 0
    assert prov["database"]["pgvector"]
    assert all(q["plan_source"] == "heuristic" and q["lane_sizes"]["text"] == 1 for q in report["queries"])


def test_run_refuses_unrequested_llm_rewriting(engine, tmp_path, monkeypatch):
    """A running Ollama server must not silently change what an evaluation measures."""
    import scenepeek.ml.llm as llm

    _setup_unit_dataset(engine, tmp_path, monkeypatch)
    monkeypatch.setattr(llm, "enabled", lambda: True)
    with pytest.raises(RuntimeError, match="did not ask for it"):
        ex.run(ex.ExperimentSpec(name="llm", dataset="unit_yaml", scope="dataset"), reports_dir=tmp_path)
    with Session(engine) as s:
        assert s.scalar(select(Experiment).where(Experiment.name == "llm")).status == "failed"


def test_heldout_spec_is_sealed_and_video_subsets_filter(engine, tmp_path, monkeypatch):
    _setup_unit_dataset(engine, tmp_path, monkeypatch)
    with pytest.raises(ex.SealedSplit):
        ex.run(ex.ExperimentSpec(name="h", dataset="unit_yaml", role="heldout"), reports_dir=tmp_path)
    with pytest.raises(ValueError):
        ex.check_role(ex.ExperimentSpec(name="x", dataset="unit_yaml", role="test"), unseal=False)
    keep = tmp_path / "keep.txt"
    keep.write_text("v1\n")
    monkeypatch.setattr(ex.provenance, "REPO", tmp_path)
    spec = ex.ExperimentSpec(name="sub", dataset="unit_yaml", subset={"videos_file": "keep.txt"})
    with ex._sync_session() as s:
        qs, _, _ = ex.load_queries(s, spec)
    assert {q.video_key for q in qs} == {"v1"}
    report = ex.run(
        ex.ExperimentSpec(name="h2", dataset="unit_yaml", role="heldout"), reports_dir=tmp_path, unseal=True
    )
    assert report["role"] == "heldout"


def test_corpus_scope_searches_the_declared_corpus_and_refuses_sealed_clips(engine, tmp_path, monkeypatch):
    ids = _setup_unit_dataset(engine, tmp_path, monkeypatch)
    monkeypatch.setattr(ex.provenance, "REPO", tmp_path)
    (tmp_path / "only_v1.txt").write_text("v1\n")
    spec = ex.ExperimentSpec(
        name="c",
        dataset="unit_yaml",
        scope="corpus",
        subset={"videos_file": "only_v1.txt"},
        corpus=[{"dataset": "unit_yaml"}],
    )
    with ex._sync_session() as s:
        qs, vids, _ = ex.load_queries(s, spec)
        assert {q.video_key for q in qs} == {"v1"}
        assert set(ex.resolve_corpus(s, spec, vids)) == {ids["v1"], ids["v2"]}  # v2 is a distractor
        (tmp_path / "eval/subsets").mkdir(parents=True)
        monkeypatch.setattr(ex, "SEALED_FILES", {"unit_yaml": ["eval/subsets/sealed.txt"]})
        (tmp_path / "eval/subsets/sealed.txt").write_text("v2\n")
        with pytest.raises(ex.SealedSplit):
            ex.resolve_corpus(s, spec, vids)
        narrow = ex.ExperimentSpec(
            name="n", dataset="unit_yaml", corpus=[{"dataset": "unit_yaml", "videos_file": "only_v1.txt"}]
        )
        assert ex.resolve_corpus(s, narrow, vids) == [ids["v1"]]
