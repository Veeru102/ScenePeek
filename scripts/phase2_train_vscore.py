"""Train the listwise video scorer (backend/scenepeek/search/vscore.py) on training ranking data.

Linear in the query-relative features, fit by listwise softmax cross-entropy (the right video vs
the other candidates) with L2; lambda chosen by 5-fold cross-validation over source videos of the
training queries. Queries whose right video is not among the candidates carry no signal and are
skipped. The temporal model used for the features must not have been trained on these queries
(pass a model trained on other data, e.g. frame-only features, or a cross-fitted one).

    backend/.venv/bin/python scripts/phase2_train_vscore.py NAME --data p2_train_corpus [...] --tempo V
        [--features all|evidence|ranks|no_tempo] [--gate]

--gate makes the weights query-dependent (w + U @ z, z = vscore.context of the candidate set).
"""

import argparse
import pickle
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np
import torch
from phase2_rank_eval import RANK, cand_features
from scenepeek.datasets.qvhighlights import parse_vid
from scenepeek.search import tempo, vscore

SUBSETS = {
    "all": vscore.NAMES,
    "evidence": vscore.EVIDENCE,
    "ranks": vscore.RANKS,
    "no_tempo": tuple(n for n in vscore.NAMES if not n.startswith("tempo")),
    "vis_ranks": ("vis_max", "vis_top5", "vis_mean", *vscore.RANKS),
}
LAMBDAS = (1e-3, 1e-2, 1e-1, 1.0)


def group(qid_video: str) -> str:
    try:
        return parse_vid(qid_video)[0]
    except (ValueError, IndexError):
        return qid_video


def fit(lists: list[tuple], lam: float, mask: np.ndarray, gate: bool = False):
    """lists: (X normalised, z normalised, index of the right video). Returns (w, U or None)."""
    m = torch.from_numpy(mask.astype(np.float32))
    w = torch.zeros(len(mask), requires_grad=True)
    nz = len(lists[0][1])
    U = torch.zeros(len(mask), nz, requires_grad=True)
    Xs = [torch.from_numpy(X) for X, _, _ in lists]
    Zs = [torch.from_numpy(z) for _, z, _ in lists]
    ys = [y for _, _, y in lists]
    params = [w, U] if gate else [w]
    opt = torch.optim.LBFGS(params, max_iter=300, line_search_fn="strong_wolfe")

    def eff(z):
        return (w + (U @ z if gate else 0.0)) * m

    def closure():
        opt.zero_grad()
        loss = sum(
            -torch.log_softmax(X @ eff(z), 0)[y]
            for X, z, y in zip(Xs, Zs, ys, strict=True)
        ) / len(Xs)
        loss = loss + lam * ((w * m) ** 2).sum()
        if gate:
            loss = loss + lam * ((U * m[:, None]) ** 2).sum()
        loss.backward()
        return loss

    opt.step(closure)
    Um = (U * m[:, None]).detach().numpy() if gate else None
    return (w * m).detach().numpy(), Um


def v1(lists, wU) -> float:
    w, U = wU
    return float(
        np.mean(
            [
                np.argmax(X @ (w + (U @ z if U is not None else 0))) == y
                for X, z, y in lists
            ]
        )
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--data", nargs="+", required=True)
    ap.add_argument("--tempo", required=True)
    ap.add_argument("--features", default="all", choices=sorted(SUBSETS))
    ap.add_argument("--gate", action="store_true")
    a = ap.parse_args()
    model = tempo.Tempo.load(a.tempo)
    raw, groups = [], []
    for name in a.data:
        d = pickle.loads((RANK / f"{name}.pkl").read_bytes())
        feats = cand_features(d, model)
        for q in d["queries"]:
            pos = [i for i, v in enumerate(q["cands"]) if v in q["gt"]]
            if pos and len(q["cands"]) > 1:
                X = feats[q["qid"]]
                raw.append((vscore.relative(X), vscore.context(X), pos[0]))
                groups.append(f"{name}:{group(q['gt'][0])}")
    allX = np.concatenate([X for X, _, _ in raw])
    mu, sd = allX.mean(0), allX.std(0) + 1e-6
    allZ = np.stack([z for _, z, _ in raw])
    zmu, zsd = allZ.mean(0), allZ.std(0) + 1e-6
    lists = [
        (((X - mu) / sd).astype(np.float32), ((z - zmu) / zsd).astype(np.float32), y)
        for X, z, y in raw
    ]
    mask = np.array([n in SUBSETS[a.features] for n in vscore.NAMES])
    ug = sorted(set(groups))
    random.Random("vscore-cv").shuffle(ug)
    fold = {g: i % 5 for i, g in enumerate(ug)}
    cv = {}
    for lam in LAMBDAS:
        accs = []
        for k in range(5):
            tr = [x for x, g in zip(lists, groups, strict=True) if fold[g] != k]
            te = [x for x, g in zip(lists, groups, strict=True) if fold[g] == k]
            accs.append(v1(te, fit(tr, lam, mask, a.gate)) * len(te))
        cv[lam] = sum(accs) / len(lists)
    lam = max(LAMBDAS, key=lambda x: (cv[x], x))
    w, U = fit(lists, lam, mask, a.gate)
    meta = {"version": a.name, "data": a.data, "tempo": a.tempo, "features": a.features, "lambda": lam, "gate": a.gate,
            "cv_v@1": {str(k): v for k, v in cv.items()}, "n": len(lists),
            "weights": {n: float(x) for n, x in zip(vscore.NAMES, w, strict=True)}}  # fmt: skip
    gate = (
        (U.astype(np.float32), zmu.astype(np.float32), zsd.astype(np.float32))
        if a.gate
        else ()
    )
    vscore.save(
        a.name,
        w.astype(np.float32),
        mu.astype(np.float32),
        sd.astype(np.float32),
        meta,
        *gate,
    )
    print(
        f"{a.name}: n={len(lists)} lambda={lam} cv v@1={cv[lam]:.3f} (train fit {v1(lists, (w, U)):.3f})"
    )
    print("  " + " ".join(f"{n}={x:+.2f}" for n, x in meta["weights"].items() if x))


if __name__ == "__main__":
    main()
