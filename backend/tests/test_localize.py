"""Dense localisation: the curve -> span method, its parity with the measured dev script, and the
integrated search stage (localizer = dense)."""

import asyncio
import importlib.util
from pathlib import Path

import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from scenepeek.models import DenseFrame, Segment, Video, VideoChunk
from scenepeek.search import localize as loc
from scenepeek.search import service
from scenepeek.search.config import SearchConfig

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "phase1_dense_siglip.py"


def _script():
    spec = importlib.util.spec_from_file_location("phase1_dense_siglip", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_span_grows_around_a_plateau():
    sim = np.full(150, 0.05, dtype=np.float32)
    sim[40:60] = 0.2
    best = loc.localize(np.arange(150.0), {"visual": sim}, {"visual": 1.0}, delta=0.5, k=10)[0]
    assert abs(best.start_s - 40) <= 2 and abs(best.end_s - 60) <= 2 and best.score > 0


def test_shorter_than_smoothing_kernel():
    for size in range(1, 7):
        ts = np.arange(float(size))
        spans = loc.localize(ts, {"visual": np.ones(size)}, {"visual": 1}, 0.5, 10)
        assert spans and all(0 <= span.start_s < span.end_s <= size for span in spans)


def test_identical_to_the_measured_dev_script():
    """The held-out/dev numbers were measured with the script; the system must compute the same spans."""
    script = _script()
    rng = np.random.default_rng(0)
    for _ in range(200):
        n = int(rng.integers(20, 400))
        sim = np.convolve(rng.standard_normal(n), np.ones(5) / 5, mode="same").astype(np.float32)
        for d in (0.25, 0.5, 0.75):
            ours = [
                (int(s.start_s), int(s.end_s))
                for s in loc.localize(np.arange(float(n)), {"v": sim}, {"v": 1}, d, 10)
            ]
            assert ours == script.peak_spans(sim, d)


def test_mixing_evidence_curves_zscores_them():
    ts = np.arange(100.0)
    vis = np.zeros(100, dtype=np.float32)
    vis[10:20] = 1.0
    txt = np.zeros(100, dtype=np.float32)
    txt[70:90] = 100.0  # a large raw scale must not dominate after z-scoring
    spans = loc.localize(ts, {"visual": vis, "text": txt}, {"visual": 1.0, "text": 1.0}, 0.5, 10)
    starts = {round(s.start_s) for s in spans[:2]}
    assert any(abs(a - 10) <= 2 for a in starts) and any(abs(a - 70) <= 2 for a in starts)


def _unit(v, i):
    out = np.zeros(768, dtype=np.float32)
    out[i] = v
    out[1 if i == 0 else 0] = np.sqrt(max(0.0, 1 - v * v))
    return out


def _seed(engine):
    with Session(engine) as s:
        ids = []
        for name, dense in (("a", True), ("b", False)):
            v = Video(title=name, original_key="k", status="ready", duration_s=150)
            s.add(v)
            s.flush()
            c = VideoChunk(video_id=v.id, index=0, start_s=0, end_s=150, status="done")
            s.add(c)
            s.flush()
            for i in range(15):
                emb = np.zeros(384, dtype=np.float32)
                emb[0] = 1.0 if name == "a" else 0.9
                emb[1] = 0 if name == "a" else 0.4
                s.add(
                    Segment(
                        video_id=v.id,
                        chunk_id=c.id,
                        index=i,
                        start_s=i * 10.0,
                        end_s=i * 10.0 + 10,
                        text=f"{name} {i}",
                        text_embedding=emb.tolist(),
                    )
                )
            if dense:
                for t in range(150):
                    sim = 0.3 if 100 <= t < 120 else 0.05
                    s.add(
                        DenseFrame(
                            video_id=v.id,
                            chunk_id=c.id,
                            t_s=float(t),
                            model="m",
                            embedding=_unit(sim, 0).tolist(),
                        )
                    )
            ids.append(v.id)
        s.commit()
        return ids


def test_search_relocalises_inside_the_top_videos(engine, test_db_url, monkeypatch):
    a, b = _seed(engine)
    q_text = np.zeros(384, dtype=np.float32)
    q_text[0] = 1.0
    monkeypatch.setattr(service, "_encode", lambda p, on, tm=None: {"text": q_text, "visual": _unit(1.0, 0)})
    cfg = SearchConfig(
        lanes={"text": 1.0}, router="fixed", rerank=False, localizer="dense", max_hits_per_video=2
    )

    async def go(include_trace):
        aeng = create_async_engine(test_db_url.replace("+psycopg", "+asyncpg"))
        monkeypatch.setattr(service, "get_sessionmaker", lambda: async_sessionmaker(aeng))
        async with AsyncSession(aeng) as s:
            res = await service.search(
                s, "anything", service.SearchOptions(limit=5, config=cfg, include_visual_trace=include_trace)
            )
        await aeng.dispose()
        return res

    res = asyncio.run(go(True))
    plain = asyncio.run(go(False))
    assert plain.visual_traces == {}
    assert [(h.video.id, h.start_s, h.end_s) for h in plain.hits] == [
        (h.video.id, h.start_s, h.end_s) for h in res.hits
    ]
    assert set(res.visual_traces) == {a}
    assert max(res.visual_traces[a], key=lambda point: point[1])[0] in range(100, 120)
    top = res.hits[0]
    assert top.video.id == a and abs(top.start_s - 100) <= 2 and abs(top.end_s - 120) <= 2
    assert top.segment.video_id == a and top.segment.start_s >= 90 and top.segment.end_s <= 130
    assert "localize" in res.timings_ms
    # video b has no dense rows: its segment hits are kept (fallback), ranked after video a
    assert any(h.video.id == b for h in res.hits)
    assert [h.video.id for h in res.hits].index(b) > 0


def test_interleave_puts_each_videos_best_span_first(engine, test_db_url, monkeypatch):
    a, b = _seed(engine)
    q_text = np.zeros(384, dtype=np.float32)
    q_text[0] = 1.0
    monkeypatch.setattr(service, "_encode", lambda p, on, tm=None: {"text": q_text, "visual": _unit(1.0, 0)})

    async def go(order):
        cfg = SearchConfig(
            lanes={"text": 1.0},
            router="fixed",
            rerank=False,
            localizer="dense",
            max_hits_per_video=3,
            localize_order=order,
        )
        aeng = create_async_engine(test_db_url.replace("+psycopg", "+asyncpg"))
        monkeypatch.setattr(service, "get_sessionmaker", lambda: async_sessionmaker(aeng))
        async with AsyncSession(aeng) as s:
            res = await service.search(s, "anything", service.SearchOptions(limit=6, config=cfg))
        await aeng.dispose()
        return [h.video.id for h in res.hits]

    grouped, mixed = asyncio.run(go("video")), asyncio.run(go("interleave"))
    assert grouped[0] == mixed[0] == a  # the top hit never changes
    assert sorted(map(str, grouped)) == sorted(map(str, mixed))  # same hits, reordered
    assert grouped[1] == a and mixed[1] == b
    assert sum(v == b for v in grouped) <= 3  # the fallback video obeys max_hits_per_video too


def test_dense_write_replaces_a_chunks_rows(engine):
    from scenepeek.pipeline import dense

    with Session(engine) as s:
        v = Video(title="v", original_key="k", status="ready")
        s.add(v)
        s.flush()
        c = VideoChunk(video_id=v.id, index=0, start_s=0, end_s=60, status="done")
        s.add(c)
        s.flush()
        vecs = np.eye(768, dtype=np.float32)[:3]
        dense.write(s, v.id, c.id, [0.0, 1.0, 2.0], vecs, "m")
        dense.write(s, v.id, c.id, [0.0, 1.0], vecs[:2], "m")  # a retry rewrites, never duplicates
        s.commit()
        rows = s.query(DenseFrame).filter_by(chunk_id=c.id).order_by(DenseFrame.t_s).all()
        assert [r.t_s for r in rows] == [0.0, 1.0] and abs(float(list(rows[1].embedding)[1]) - 1) < 1e-3


def test_dense_lane_maps_nearest_seconds_to_their_segments(engine, test_db_url, monkeypatch):
    a, _ = _seed(engine)
    monkeypatch.setattr(service, "_encode", lambda p, on, tm=None: {"visual": _unit(1.0, 0)})
    cfg = SearchConfig(
        lanes={"dense": 1.0}, router="fixed", rerank=False, max_hits_per_video=3, dedup_window_s=0
    )

    async def go():
        aeng = create_async_engine(test_db_url.replace("+psycopg", "+asyncpg"))
        monkeypatch.setattr(service, "get_sessionmaker", lambda: async_sessionmaker(aeng))
        async with AsyncSession(aeng) as s:
            res = await service.search(s, "anything", service.SearchOptions(limit=3, config=cfg))
        await aeng.dispose()
        return res

    res = asyncio.run(go())
    assert res.lanes_run == ["dense"]
    assert {(h.video.id, h.start_s) for h in res.hits[:2]} == {(a, 100.0), (a, 110.0)}


def test_embed_span_timestamps_and_boundary(monkeypatch, tmp_path):
    from PIL import Image

    from scenepeek.pipeline import dense

    def fake_sample(src, out_dir, start, end, fps, width):
        paths = []
        for i in range(int(end - start) + 1):  # ffmpeg may emit one frame on the end boundary
            p = out_dir / f"f_{i:05d}.jpg"
            Image.new("RGB", (8, 8)).save(p)
            paths.append(p)
        return paths

    monkeypatch.setattr(dense.media, "cached", lambda *a, **k: tmp_path / "web.mp4")
    monkeypatch.setattr(dense.media, "workdir", lambda *a: tmp_path / "dense")
    (tmp_path / "dense").mkdir()
    sibling = tmp_path / "dense" / "other-attempt"
    sibling.mkdir()
    monkeypatch.setattr(dense.media, "sample_frames", fake_sample)
    monkeypatch.setattr(dense.siglip, "embed_images", lambda ims: np.ones((len(ims), 768), dtype=np.float32))
    ts, vecs = dense.embed_span("v", 1, 60.0, 120.0)
    assert ts[0] == 60.0 and ts[-1] == 119.0 and len(ts) == 60 and vecs.shape == (60, 768)
    assert list((tmp_path / "dense").iterdir()) == [sibling]  # only our attempt is cleaned up


def test_sharpest_gate_picks_the_curve_with_a_clear_peak():
    ts = np.arange(120.0)
    rng = np.random.default_rng(0)
    flat_vis = rng.normal(0, 0.01, 120).astype(np.float32)  # frames say nothing
    txt = np.zeros(120, dtype=np.float32)
    txt[30:40] = 0.8  # one segment of transcript matches the query
    best = loc.localize(
        ts, {"visual": flat_vis, "text": txt}, {"visual": 1, "text": 1}, 0.5, 5, gate="sharpest"
    )[0]
    assert abs(best.start_s - 30) <= 2 and abs(best.end_s - 40) <= 2
    vis = np.zeros(120, dtype=np.float32)
    vis[80:95] = 0.3
    noisy_txt = rng.normal(0, 0.05, 120).astype(np.float32)  # unrelated speech: no clear peak
    best = loc.localize(
        ts, {"visual": vis, "text": noisy_txt}, {"visual": 1, "text": 1}, 0.5, 5, gate="sharpest"
    )[0]
    assert abs(best.start_s - 80) <= 2


def test_localize_mix_lets_a_sharp_dense_peak_outrank_a_better_text_match(engine, test_db_url, monkeypatch):
    with Session(engine) as s:
        ids = {}
        for name, text_sim, peak in (("flat", 1.0, False), ("sharp", 0.9, True)):
            v = Video(title=name, original_key="k", status="ready", duration_s=60)
            s.add(v)
            s.flush()
            c = VideoChunk(video_id=v.id, index=0, start_s=0, end_s=60, status="done")
            s.add(c)
            s.flush()
            emb = np.zeros(384, dtype=np.float32)
            emb[0], emb[1] = text_sim, np.sqrt(1 - text_sim**2)
            s.add(
                Segment(
                    video_id=v.id,
                    chunk_id=c.id,
                    index=0,
                    start_s=0,
                    end_s=60,
                    text=name,
                    text_embedding=emb.tolist(),
                )
            )
            for t in range(60):
                sim = 0.4 if peak and 20 <= t < 30 else (0.05 if peak else 0.05 + 0.002 * (t % 3))
                s.add(
                    DenseFrame(
                        video_id=v.id,
                        chunk_id=c.id,
                        t_s=float(t),
                        model="m",
                        embedding=_unit(sim, 0).tolist(),
                    )
                )
            ids[name] = v.id
        s.commit()
    q_text = np.zeros(384, dtype=np.float32)
    q_text[0] = 1.0
    monkeypatch.setattr(service, "_encode", lambda p, on, tm=None: {"text": q_text, "visual": _unit(1.0, 0)})

    async def top(mix):
        cfg = SearchConfig(
            lanes={"text": 1.0}, router="fixed", rerank=False, localizer="dense", localize_mix=mix
        )
        aeng = create_async_engine(test_db_url.replace("+psycopg", "+asyncpg"))
        monkeypatch.setattr(service, "get_sessionmaker", lambda: async_sessionmaker(aeng))
        async with AsyncSession(aeng) as s:
            res = await service.search(s, "anything", service.SearchOptions(limit=4, config=cfg))
        await aeng.dispose()
        return res.hits[0].video.id

    assert asyncio.run(top(0.0)) == ids["flat"]
    assert asyncio.run(top(2.0)) == ids["sharp"]
