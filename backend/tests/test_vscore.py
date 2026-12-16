import numpy as np

from scenepeek.search import vscore


def _X(n=5, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, len(vscore.NAMES))).astype(np.float32)
    X[-1, : len(vscore.EVIDENCE)] = np.nan  # a candidate without evidence
    return X


def test_context_ignores_missing_candidates():
    X = _X()
    z = vscore.context(X)
    assert z.shape == (len(vscore.CONTEXT),)
    col = X[:-1, vscore.NAMES.index("vis_max")]
    assert np.isclose(z[0], col.max() - np.median(col))


def test_zero_gate_equals_plain_scorer():
    X, d = _X(), len(vscore.NAMES)
    rng = np.random.default_rng(1)
    w, mu, sd = rng.normal(size=d), np.zeros(d), np.ones(d)
    plain = vscore.Scorer(w, mu, sd, {})
    nz = len(vscore.CONTEXT)
    gated = vscore.Scorer(w, mu, sd, {}, np.zeros((d, nz)), np.zeros(nz), np.ones(nz))
    assert np.allclose(plain.score(X), gated.score(X))


def test_gate_changes_weights_with_context():
    d, nz = len(vscore.NAMES), len(vscore.CONTEXT)
    U = np.zeros((d, nz))
    U[vscore.NAMES.index("text_max"), vscore.CONTEXT.index("spread_text")] = 1.0
    s = vscore.Scorer(np.zeros(d), np.zeros(d), np.ones(d), {}, U, np.zeros(nz), np.ones(nz))
    w = s.weights(_X())
    assert np.count_nonzero(w) == 1 and w[vscore.NAMES.index("text_max")] > 0


def test_save_load_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(vscore, "WEIGHTS_DIR", tmp_path)
    d, nz = len(vscore.NAMES), len(vscore.CONTEXT)
    U = np.ones((d, nz), dtype=np.float32)
    vscore.save("g", np.ones(d), np.zeros(d), np.ones(d), {"x": 1}, U, np.zeros(nz), np.ones(nz))
    vscore.save("p", np.ones(d), np.zeros(d), np.ones(d), {"x": 1})
    vscore.load.cache_clear()
    assert vscore.load("g").U is not None and vscore.load("p").U is None
    vscore.load.cache_clear()


def test_uses_reports_features_with_weight_or_gate():
    d, nz = len(vscore.NAMES), len(vscore.CONTEXT)
    w = np.zeros(d)
    w[vscore.NAMES.index("vis_top5")] = 1.0
    s = vscore.Scorer(w, np.zeros(d), np.ones(d), {})
    assert s.uses(["vis_top5"]) and not s.uses(vscore.TEMPO)
    U = np.zeros((d, nz))
    U[vscore.NAMES.index("tempo_max"), 0] = 0.5
    g = vscore.Scorer(w, np.zeros(d), np.ones(d), {}, U, np.zeros(nz), np.ones(nz))
    assert g.uses(vscore.TEMPO)
