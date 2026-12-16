import numpy as np

from scenepeek.search import rescore, tempo, vscore


def _tempo(k=2, hidden=4, seed=0):
    rng = np.random.default_rng(seed)
    n_in = 8 + k + 3
    w = {
        "P": rng.normal(size=(k, 768)), "b1": np.zeros(hidden),
        "W1": rng.normal(size=(hidden, n_in, 5)) * 0.1,
        "W2": rng.normal(size=(hidden, hidden, 5)) * 0.1, "b2": np.zeros(hidden),
        "W3": rng.normal(size=(hidden, hidden, 5)) * 0.1, "b3": np.zeros(hidden),
        "W4": rng.normal(size=(1, hidden, 1)), "b4": np.zeros(1),
        "Fw": np.zeros((2 * hidden, 768 + 384)), "Fb": np.zeros(2 * hidden),
    }  # fmt: skip
    return tempo.Tempo(w, {"bge_dim": 384, "delta": 0.5})


def _ev(T, peak, rng):
    vis = rng.normal(0, 0.01, T).astype(np.float32)
    vis[peak : peak + 5] += 0.2
    segs = [
        {"start_s": float(a), "end_s": float(a + 10), "text": "", "ocr_text": "", "text_sim": None}
        for a in range(0, T, 10)
    ]
    return rescore.VideoEvidence(
        np.arange(T, dtype=np.float64), vis, rng.normal(size=(T, 2)).astype(np.float32), segs
    )


def test_candidates_union_keeps_both_ranks():
    cands, rd, rn = rescore.candidates(["a", "a", "b", "c"], ["d", "b", "e"], 2)
    assert cands == ["a", "b", "d"]
    assert rd == {"a": 0, "b": 1} and rn == {"d": 0, "b": 1}


def test_without_scorer_the_phase1_order_is_kept_and_missing_evidence_has_no_spans():
    rng = np.random.default_rng(0)
    ev = {"a": _ev(60, 10, rng), "d": _ev(80, 40, rng)}
    cands, rd, rn = rescore.candidates(["a", "b"], ["d", "a"], 5)
    out = rescore.rescore(
        "a dog", rng.normal(size=768).astype(np.float32), None, cands, ev, rd, rn, _tempo(), None, 3
    )
    assert [r.video for r in out] == ["a", "b", "d"]
    assert out[1].spans == [] and out[0].spans and out[2].spans


def test_scorer_reorders_videos_by_relative_visual_evidence():
    rng = np.random.default_rng(1)
    ev = {"a": _ev(60, 10, rng), "b": _ev(60, 30, rng)}
    ev["b"].vis[30:35] += 0.3  # b matches the query more strongly
    w = np.zeros(len(vscore.NAMES), dtype=np.float32)
    w[vscore.NAMES.index("vis_top5")] = 1.0
    vs = vscore.Scorer(w, np.zeros_like(w), np.ones_like(w), {})
    cands, rd, rn = rescore.candidates(["a", "b"], [], 5)
    out = rescore.rescore(
        "x", rng.normal(size=768).astype(np.float32), None, cands, ev, rd, rn, _tempo(), vs, 3
    )
    assert [r.video for r in out] == ["b", "a"]


def test_interleave_takes_each_videos_best_span_first():
    from scenepeek.search.localize import Span

    r1 = rescore.Ranked("a", 1.0, [Span(0, 5, 1.0), Span(10, 15, 0.5)])
    r2 = rescore.Ranked("b", 0.5, [Span(3, 8, 0.9)])
    got = [(r.video, s.start_s) for r, s in rescore.interleave([r1, r2], 10)]
    assert got == [("a", 0), ("b", 3), ("a", 10)]


def test_without_temporal_model_spans_follow_the_visual_peak_and_feature_scorer_ranks():
    rng = np.random.default_rng(3)
    ev = {"a": _ev(60, 10, rng), "b": _ev(80, 40, rng)}
    ev["b"].vis[40:45] += 0.3  # b has the stronger visual evidence
    q = rng.normal(size=768).astype(np.float32)
    ranked = rescore.rescore(
        "q", q, None, ["a", "b"], ev, {"a": 0, "b": 1}, {}, None, vscore.load("feature:vis_top5"), 3
    )
    assert [r.video for r in ranked] == ["b", "a"]
    best = ranked[0].spans[0]
    assert best.start_s <= 42 <= best.end_s


def test_unknown_feature_scorer_is_rejected():
    import pytest

    with pytest.raises(ValueError):
        vscore.load("feature:nope")


def test_tempo_spans_match_the_one_stage_path():
    rng = np.random.default_rng(5)
    tm = _tempo()
    ev = {"a": _ev(60, 10, rng), "b": _ev(80, 40, rng)}
    q = rng.normal(size=768).astype(np.float32)
    ranked = rescore.rescore("q", q, None, ["a", "b"], ev, {"a": 0, "b": 1}, {}, tm, None, 3)
    for r in ranked:
        assert rescore.tempo_spans("q", q, None, ev[r.video], tm, 3) == r.spans


def test_without_spans_order_is_unchanged_and_spans_are_empty():
    rng = np.random.default_rng(6)
    ev = {"a": _ev(60, 10, rng), "b": _ev(80, 40, rng)}
    q = rng.normal(size=768).astype(np.float32)
    vs = vscore.load("feature:vis_top5")
    full = rescore.rescore("q", q, None, ["a", "b"], ev, {"a": 0, "b": 1}, {}, None, vs, 3)
    lazy = rescore.rescore("q", q, None, ["a", "b"], ev, {"a": 0, "b": 1}, {}, None, vs, 3, with_spans=False)
    assert [r.video for r in full] == [r.video for r in lazy]
    assert all(r.spans == [] for r in lazy)
