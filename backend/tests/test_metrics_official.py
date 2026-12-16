"""Our temporal-grounding metrics must equal the official QVHighlights evaluation.

The fixture holds 400 randomized rankings (multi-window GT, near-duplicates, duplicates, >10 preds)
scored by the official moment_detr standalone_eval code; see the fixture's "source" field."""

import json
from pathlib import Path

import pytest

from scenepeek.eval.metrics import Range, average_precision_at_iou, iou, mean_ap, recall_at_iou

FIX = json.loads((Path(__file__).parent / "fixtures" / "qvh_official_cases.json").read_text())


def _r(w):
    return Range("q", float(w[0]), float(w[1]))


@pytest.mark.parametrize("case", FIX["cases"], ids=lambda c: f"{len(c['gt'])}gt-{len(c['pred'])}pred")
def test_ap_matches_official(case):
    hits = [_r(w) for w in case["pred"][:10]]  # compute_mr_ap(max_pred_windows=10)
    gt = [_r(w) for w in case["gt"]]
    ours = [average_precision_at_iou(hits, gt, t) for t in FIX["thresholds"]]
    assert ours == pytest.approx(case["ap"], abs=1e-9)
    assert mean_ap(hits, gt) == pytest.approx(sum(case["ap"]) / len(case["ap"]), abs=1e-9)


@pytest.mark.parametrize("case", FIX["cases"][:100])
def test_r1_matches_official(case):
    hits, gt = [_r(case["pred"][0])], [_r(w) for w in case["gt"]]
    assert max(iou(hits[0], g) for g in gt) == pytest.approx(case["r1_iou"], abs=1e-9)
    for thr in (0.3, 0.5, 0.7):
        assert recall_at_iou(hits, gt, 1, thr) == float(case["r1_iou"] >= thr)


def test_center_hit_cannot_be_gamed_by_long_spans():
    from scenepeek.eval.metrics import Range, center_metrics

    chapter = [Range("v", 100.0, 200.0)]
    assert center_metrics([Range("v", 140.0, 150.0)], chapter) == {"c@1": 1.0, "cmrr": 1.0}
    assert center_metrics([Range("v", 0.0, 600.0)], chapter)["c@1"] == 0.0  # midpoint 300 is outside
    assert center_metrics([Range("w", 140.0, 150.0), Range("v", 170.0, 210.0)], chapter) == {
        "c@1": 0.0,
        "cmrr": 0.5,
    }
