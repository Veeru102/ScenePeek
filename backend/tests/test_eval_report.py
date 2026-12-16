import pytest

from scenepeek.eval.metrics import Range, lane_attribution
from scenepeek.eval.report import paired_bootstrap
from scenepeek.eval.runner import apply_overrides


def test_paired_bootstrap_is_deterministic_and_brackets_mean():
    deltas = [0.1, 0.2, 0.05, 0.3, 0.15]
    a = paired_bootstrap(deltas, n=500, seed=7)
    b = paired_bootstrap(deltas, n=500, seed=7)
    assert a == b
    mean, lo, hi = a
    assert abs(mean - 0.16) < 1e-9
    assert lo <= mean <= hi
    assert lo > 0  # every delta is positive, so the CI must exclude zero


def test_paired_bootstrap_mixed_signs_straddles_zero():
    _, lo, hi = paired_bootstrap([0.5, -0.5, 0.4, -0.4, 0.0], n=500)
    assert lo < 0 < hi


def test_paired_bootstrap_empty():
    assert paired_bootstrap([]) == (0.0, 0.0, 0.0)


def test_lane_attribution_from_lanes():
    rel = [Range("v", 100.0, 110.0)]
    lanes = {
        "text": [Range("v", 0, 10), Range("v", 102, 112)],  # found at rank 2
        "visual": [Range("v", 500, 510)],  # missed
        "ocr": [Range("v", 100, 110)],  # found at rank 1
    }
    out = lane_attribution(lanes, rel, tolerance_s=3.0, k=10)
    assert out["lanes"]["text"] == {"first_rank": 2, "hit@10": 1.0}
    assert out["lanes"]["visual"] == {"first_rank": None, "hit@10": 0.0}
    assert out["lanes"]["ocr"]["first_rank"] == 1
    assert out["ceiling"] is True
    assert out["unique"] is None  # two lanes found it

    only_ocr = lane_attribution({"text": [Range("v", 0, 10)], "ocr": lanes["ocr"]}, rel)
    assert only_ocr["unique"] == "ocr"

    nothing = lane_attribution({"text": [Range("v", 0, 10)]}, rel)
    assert nothing["ceiling"] is False and nothing["unique"] is None


def test_lane_attribution_respects_k():
    rel = [Range("v", 100.0, 110.0)]
    deep = {"text": [Range("v", 1000 + i * 20, 1005 + i * 20) for i in range(20)] + [Range("v", 100, 110)]}
    assert lane_attribution(deep, rel, k=10)["lanes"]["text"]["first_rank"] is None


def test_apply_overrides_coerces_and_rejects_bad_values():
    prev = apply_overrides({"weight_ocr": 0, "rrf_k": "70"})  # int -> float, str -> int
    try:
        from scenepeek.core.config import get_settings

        s = get_settings()
        assert s.weight_ocr == 0.0 and isinstance(s.weight_ocr, float)
        assert s.rrf_k == 70 and isinstance(s.rrf_k, int)
    finally:
        apply_overrides(prev)
    with pytest.raises(KeyError):
        apply_overrides({"weight_ocrr": 0.5})
    with pytest.raises(ValueError):
        apply_overrides({"weight_ocr": None})
    with pytest.raises(TypeError):
        apply_overrides({"rerank_enabled": "no"})
    with pytest.raises(TypeError):
        apply_overrides({"rrf_k": "seventy"})


def test_search_config_overrides_are_validated():
    import pytest

    from scenepeek.search.config import SearchConfig

    cfg = SearchConfig(lanes={"text": 1.0, "visual": 0.8}, rerank=True)
    out = cfg.with_overrides({"lanes": {"visual": 0}, "rerank": False, "rrf_k": "70"})
    assert out.lanes == {"text": 1.0, "visual": 0.0} and out.rerank is False and out.rrf_k == 70
    assert cfg.lanes["visual"] == 0.8  # frozen: the original is untouched
    with pytest.raises(KeyError):
        cfg.with_overrides({"weight_visual": 0.0})
    with pytest.raises(KeyError):
        cfg.with_overrides({"lanes": {"vision": 0.0}})
    with pytest.raises(TypeError):
        cfg.with_overrides({"rerank": "no"})
    with pytest.raises(ValueError):
        cfg.with_overrides({"fusion": None})


# -- statistics + comparability guard (eval protocol v2) ---------------------------------------


def test_holm_matches_textbook_example():
    from scenepeek.eval.report import holm

    # p = .01 .04 .03 .005 -> sorted .005 .01 .03 .04 * (4,3,2,1) = .02 .03 .06 .04 -> monotone .06
    assert holm([0.01, 0.04, 0.03, 0.005]) == pytest.approx([0.03, 0.06, 0.06, 0.02])
    assert holm([]) == []


def test_bootstrap_p_value_small_for_consistent_gain_large_for_noise():
    from scenepeek.eval.report import paired_bootstrap_test

    assert paired_bootstrap_test([0.2] * 20 + [0.1] * 20)[3] < 0.001
    assert paired_bootstrap_test([0.5, -0.5, 0.4, -0.4, 0.1, -0.1])[3] > 0.5
    assert paired_bootstrap_test([0.0] * 10)[3] == 1.0


def _report(name, sha="a" * 40, index="i1", data="d1", metric_version=2, prov=True):
    r = {
        "name": name,
        "dataset": "qvhighlights/val",
        "config": {"dataset": "qvhighlights", "scope": "video", "limit": 10, "tolerance_s": 3.0},
        "overall": {"mrr": 0.5, "n": 2},
        "queries": [{"id": "q1", "mrr": 1.0, "modality": "all"}, {"id": "q2", "mrr": 0.0, "modality": "all"}],
    }
    if prov:
        r["provenance"] = {
            "metric_version": metric_version,
            "git": {"sha": sha, "short": sha[:7], "dirty": False, "diff_sha256": None},
            "runtime": {"packages": {"torch": "2"}},
            "database": {"pgvector": "0.8.1"},
            "dataset_fingerprint": data,
            "index": {"sha256": index, "segments": 10},
            "effective": {"llm_enabled": False},
        }
    return r


def test_compare_refuses_legacy_index_dataset_and_metric_mismatches():
    from scenepeek.eval.report import NotComparable, check_comparable

    base = _report("base")
    for other in (
        _report("legacy", prov=False),
        _report("reindexed", index="i2"),
        _report("relabelled", data="d2"),
        _report("old-metric", metric_version=1),
    ):
        with pytest.raises(NotComparable):
            check_comparable([base, other])
        assert any("NOT COMPARABLE" in n for n in check_comparable([base, other], force=True))
    scoped = _report("other-scope")
    scoped["config"]["scope"] = "dataset"
    with pytest.raises(NotComparable):
        check_comparable([base, scoped])


def test_compare_allows_code_change_but_labels_it_the_treatment():
    from scenepeek.eval.report import check_comparable

    notes = check_comparable([_report("before"), _report("after", sha="b" * 40)])
    assert any("code differs" in n for n in notes)


def test_cluster_bootstrap_is_wider_when_queries_in_a_cluster_agree():
    from scenepeek.eval.report import cluster_bootstrap_test, paired_bootstrap_test

    # 10 videos x 5 identical queries: really 10 observations, not 50
    deltas = [d for d in (1, 0, 1, 0, 1, 1, 0, 1, 0, 1) for _ in range(5)]
    clusters = [str(i) for i in range(10) for _ in range(5)]
    m1, lo1, hi1, _ = paired_bootstrap_test(deltas, n=2000)
    m2, lo2, hi2, _ = cluster_bootstrap_test(deltas, clusters, n=2000)
    assert m1 == m2 == 0.6
    assert hi2 - lo2 > 1.5 * (hi1 - lo1)


def test_cluster_bootstrap_singletons_match_plain_mean():
    from scenepeek.eval.report import cluster_bootstrap_test

    mean, lo, hi, p = cluster_bootstrap_test([0.5, 0.2, 0.3], ["a", "b", "c"], n=500)
    assert abs(mean - 1 / 3) < 1e-9 and lo <= mean <= hi and p < 0.05
    assert cluster_bootstrap_test([0, 0], ["a", "b"]) == (0.0, 0.0, 0.0, 1.0)
