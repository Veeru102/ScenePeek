"""The served numpy forward must equal the trained torch module, input construction included."""

import sys
from pathlib import Path

import numpy as np
import pytest

from scenepeek.search import evidence, tempo

torch = pytest.importorskip("torch")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))


def test_numpy_forward_matches_torch_training_module():
    import phase2_train_tempo as tr

    torch.manual_seed(0)
    rng = np.random.default_rng(0)
    k, hidden, T = 4, 8, 90
    m = tr.TempoT(k, hidden, evidence.N_BASE + k + evidence.N_MASK, 768 + 384)
    with torch.no_grad():  # non-trivial FiLM so the query path is exercised
        m.film.weight.normal_(0, 0.05)
        m.film.bias.normal_(0, 0.05)
    F = rng.normal(size=(T, 768)).astype(np.float32)
    F /= np.linalg.norm(F, axis=1, keepdims=True)
    q = rng.normal(size=768).astype(np.float32)
    q /= np.linalg.norm(q)
    qb = rng.normal(size=384).astype(np.float32)
    ts = np.arange(T, dtype=np.float64)

    def seg(a):
        hit = a == 30
        return {
            "start_s": a,
            "end_s": a + 10.0,
            "text": "gradient descent" if hit else "other words",
            "ocr_text": "slide: gradient" if hit else "",
            "text_embedding": rng.normal(size=384).astype(np.float32),
        }

    segs = [seg(a) for a in range(0, T, 10)]
    e = {
        "F": F,
        "q_sig": q,
        "q_bge": qb,
        "ts": ts,
        "segs": segs,
        "text": "gradient descent",
        "gt": [(30.0, 40.0)],
    }
    base, masks = tr.base_inputs(e, e)
    qvec = torch.from_numpy(np.concatenate([q, qb]))
    with torch.no_grad():
        want = m(
            torch.from_numpy(F), torch.from_numpy(q), qvec, torch.from_numpy(base), torch.from_numpy(masks)
        )
        want = want.numpy()
    model = tempo.Tempo(m.export(), {"bge_dim": 384})
    vis = F @ q
    proj = F @ model.proj_vectors(q).T  # what SQL computes: frame . (P_k * q)
    seg = evidence.segment_curves(ts, segs, "gradient descent", qb)
    got = model.curve(vis, proj, seg, q, qb)
    assert seg["masks"] == {"text": 1.0, "lexical": 1.0, "ocr": 1.0}
    np.testing.assert_allclose(got, want, rtol=1e-4, atol=1e-4)


def test_missing_modalities_are_masked_not_guessed():
    ts = np.arange(20, dtype=np.float64)
    seg = evidence.segment_curves(
        ts,
        [{"start_s": 0.0, "end_s": 20.0, "text": "", "ocr_text": "", "text_embedding": None}],
        "a dog runs",
        None,
    )
    assert seg["masks"] == {"text": 0.0, "lexical": 0.0, "ocr": 0.0}
    assert all(float(np.abs(c).sum()) == 0.0 for c in seg["curves"].values())
