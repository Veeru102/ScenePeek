"""Train the temporal grounding model (backend/scenepeek/search/tempo.py) on training data only.

Objective per query (its own video = positive):
    per-second BCE on the positive video's frames (in a ground-truth window = 1)
  + alpha * per-second BCE on NEG sampled hard-negative videos (all 0)
  + beta  * listwise softmax CE over [positive, negatives] of tempo.video_score (top-5 mean logit)
Hard negatives: the videos of the same kind (QVH frame-only features, or library videos with
segments, never mixed, so modality masks cannot leak the label) with the highest top-5 visual
similarity to the query. Early stopping and the span threshold delta use 10 % of the training
source videos (grouped split); dev and held-out sets are never read here.

    backend/.venv/bin/python scripts/phase2_train_tempo.py NAME SOURCE [SOURCE ...] [--epochs 12]
SOURCE: qvh_features | a spec path (library examples, e.g. eval/experiments/qvh_train.yaml)
"""

import argparse
import json
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np
import phase2_data as data
import torch
from scenepeek.eval.metrics import Range, mean_ap, recall_at_iou
from scenepeek.search import evidence, localize, tempo
from torch import nn

DELTAS = (0.25, 0.5, 0.75)
EMPTY = {"curves": None, "masks": {"text": 0.0, "lexical": 0.0, "ocr": 0.0}}


def base_inputs(q: dict, v: dict) -> tuple[np.ndarray, np.ndarray]:
    """Parameter-free columns of evidence.features for query q over video v."""
    F = v["F"].astype(np.float32)
    vis = F @ q["q_sig"]
    if v["segs"]:
        seg = evidence.segment_curves(v["ts"], v["segs"], q["text"], q["q_bge"])
    else:
        seg = {
            "curves": {c: np.zeros_like(vis) for c in ("text", "lexical", "ocr")},
            "masks": EMPTY["masks"],
        }
    x = evidence.features(vis, np.zeros((len(vis), 0), dtype=np.float32), seg)
    return x[:, : evidence.N_BASE], x[:, evidence.N_BASE :]


def labels(ts: np.ndarray, gt) -> np.ndarray:
    y = np.zeros(len(ts), dtype=np.float32)
    for a, b in gt:
        y[(ts >= a) & (ts < b)] = 1.0
    return y


class TempoT(nn.Module):
    def __init__(self, k: int, hidden: int, n_in: int, qdim: int):
        super().__init__()
        self.P = nn.Parameter(
            torch.randn(k, 768) * 8.0
        )  # f.q terms are ~1/768: unit-scale projections
        self.c1 = nn.Conv1d(n_in, hidden, 5, padding=2)
        self.c2 = nn.Conv1d(hidden, hidden, 5, dilation=2, padding=4)
        self.c3 = nn.Conv1d(hidden, hidden, 5, dilation=4, padding=8)
        self.c4 = nn.Conv1d(hidden, 1, 1)
        self.film = nn.Linear(qdim, 2 * hidden)
        nn.init.zeros_(self.film.weight)
        nn.init.zeros_(self.film.bias)
        self.act = nn.GELU(approximate="tanh")
        self.hidden = hidden

    def forward(self, F, q_sig, qvec, base, masks):
        proj = (F * q_sig) @ self.P.T  # (T, K)
        x = torch.cat([base, proj, masks], dim=1).T[None]  # (1, n_in, T)
        h1 = self.act(self.c1(x))
        h2 = self.act(self.c2(h1)) + h1
        film = self.film(qvec)
        h2 = h2 * (1 + film[: self.hidden, None]) + film[self.hidden :, None]
        h3 = self.act(self.c3(h2)) + h2
        return self.c4(h3)[0, 0]

    def export(self) -> dict[str, np.ndarray]:
        def g(t):
            return t.detach().cpu().numpy()

        return {"P": g(self.P), "W1": g(self.c1.weight), "b1": g(self.c1.bias), "W2": g(self.c2.weight),
                "b2": g(self.c2.bias), "W3": g(self.c3.weight), "b3": g(self.c3.bias), "W4": g(self.c4.weight),
                "b4": g(self.c4.bias), "Fw": g(self.film.weight), "Fb": g(self.film.bias)}  # fmt: skip


def vscore_t(logit: torch.Tensor) -> torch.Tensor:
    k = min(tempo.TOPK, logit.shape[0])
    return torch.topk(logit, k).values.mean()


class Bank:
    """Videos by key, with float32 frame tensors cached; queries' pair inputs cached by (qid, video)."""

    def __init__(self, exs: list[dict]):
        self.v: dict[str, dict] = {}
        for e in exs:
            self.v.setdefault(
                e["video"],
                {"F": e["F"], "ts": e["ts"], "segs": e["segs"], "kind": kind(e)},
            )
        self._F: dict[str, torch.Tensor] = {}
        self._pair: dict[tuple, tuple] = {}

    def F(self, key: str) -> torch.Tensor:
        if key not in self._F:
            self._F[key] = torch.from_numpy(self.v[key]["F"].astype(np.float32))
        return self._F[key]

    def pair(self, q: dict, key: str) -> tuple[torch.Tensor, torch.Tensor]:
        k = (q["dataset"], q["qid"], key)
        if k not in self._pair:
            b, m = base_inputs(q, self.v[key])
            self._pair[k] = (torch.from_numpy(b), torch.from_numpy(m))
        return self._pair[k]


def kind(e: dict) -> str:
    return "frames" if e["segs"] is None else "library"


def hard_negatives(exs: list[dict], bank: Bank, m: int) -> None:
    """e['negs']: the m same-kind videos with the highest top-5 visual similarity (not its own)."""
    for kd in ("frames", "library"):
        keys = [k for k, v in bank.v.items() if v["kind"] == kd]
        qs = [e for e in exs if kind(e) == kd]
        if not qs or len(keys) < 2:
            continue
        Q = np.stack([e["q_sig"] for e in qs]).astype(np.float32)  # (nq, 768)
        S = np.empty((len(keys), len(qs)), dtype=np.float32)
        for i, k in enumerate(keys):
            sims = bank.v[k]["F"].astype(np.float32) @ Q.T  # (T, nq)
            t = min(5, len(sims))
            S[i] = np.sort(sims, axis=0)[-t:].mean(axis=0) if t else -1.0
        for j, e in enumerate(qs):
            order = np.argsort(-S[:, j])
            e["negs"] = [keys[i] for i in order[: m + 1] if keys[i] != e["video"]][:m]


def decode(ts: np.ndarray, curve: np.ndarray, delta: float, video: str) -> list[Range]:
    spans = localize.localize(ts, {"m": curve}, {"m": 1.0}, delta, 10)
    return [Range(video, s.start_s, s.end_s) for s in spans]


def logits_for(
    model, bank: Bank, q: dict, key: str, qvec: torch.Tensor, qs: torch.Tensor
) -> torch.Tensor:
    b, m = bank.pair(q, key)
    return model(bank.F(key), qs, qvec, b, m)


def evaluate(model: TempoT, exs: list[dict], bank: Bank, delta: float) -> dict:
    """Localisation in the own video, and video@1 of the own video among itself + its negatives."""
    model.eval()
    r1, maps, v1 = [], [], []
    with torch.no_grad():
        for e in exs:
            qs, qvec = torch.from_numpy(e["q_sig"]), torch.from_numpy(e["qvec"])
            logit = logits_for(model, bank, e, e["video"], qvec, qs).numpy()
            hits = decode(e["ts"], logit, delta, e["video"])
            rel = [Range(e["video"], a, b) for a, b in e["gt"]]
            r1.append(recall_at_iou(hits, rel, 1, 0.5))
            maps.append(mean_ap(hits, rel))
            own = tempo.video_score(logit)
            others = [
                tempo.video_score(logits_for(model, bank, e, k, qvec, qs).numpy())
                for k in e["negs"]
            ]
            v1.append(float(all(own > o for o in others)))
    model.train()
    return {
        "r1@0.5": float(np.mean(r1)),
        "map": float(np.mean(maps)),
        "v@1": float(np.mean(v1)),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("sources", nargs="+")
    ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--k", type=int, default=16)
    ap.add_argument("--hidden", type=int, default=32)
    ap.add_argument("--lr", type=float, default=2e-3)
    ap.add_argument("--wd", type=float, default=1e-3)
    ap.add_argument(
        "--neg", type=int, default=4, help="negatives sampled per query per step"
    )
    ap.add_argument("--neg-pool", type=int, default=16)
    ap.add_argument("--alpha", type=float, default=0.5)
    ap.add_argument("--beta", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    torch.manual_seed(a.seed)
    exs: list[dict] = []
    for src in a.sources:
        exs += data.qvh_features() if src == "qvh_features" else data.library(src)
    for e in exs:
        e["qvec"] = np.concatenate([e["q_sig"], e["q_bge"]]).astype(np.float32)
    bank = Bank(exs)
    hard_negatives(exs, bank, a.neg_pool)
    groups = sorted({e["group"] for e in exs})
    random.Random(f"tempo-val-{a.seed}").shuffle(groups)
    val_g = set(groups[: max(1, len(groups) // 10)])
    tr = [e for e in exs if e["group"] not in val_g]
    va = [e for e in exs if e["group"] in val_g]
    pos = sum(float(labels(e["ts"], e["gt"]).sum()) for e in tr)
    tot = sum(len(e["ts"]) for e in tr)
    pw = torch.tensor(min(10.0, (tot - pos) / max(pos, 1.0)))
    print(
        f"train {len(tr)} / val {len(va)} queries; {len(bank.v)} videos; pos_weight {pw:.2f}",
        flush=True,
    )
    model = TempoT(a.k, a.hidden, evidence.N_BASE + a.k + evidence.N_MASK, 768 + 384)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=a.wd)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, a.epochs)
    bce_pos = nn.BCEWithLogitsLoss(pos_weight=pw)
    bce = nn.BCEWithLogitsLoss()
    best, best_state, history = -1.0, None, []
    rng = random.Random(a.seed)
    for ep in range(a.epochs):
        rng.shuffle(tr)
        total = 0.0
        for i in range(0, len(tr), 16):
            batch = tr[i : i + 16]
            opt.zero_grad()
            loss = torch.zeros(())
            for e in batch:
                qs, qvec = torch.from_numpy(e["q_sig"]), torch.from_numpy(e["qvec"])
                lp = logits_for(model, bank, e, e["video"], qvec, qs)
                y = torch.from_numpy(labels(e["ts"], e["gt"]))
                loss = loss + bce_pos(lp, y)
                negs = rng.sample(e["negs"], min(a.neg, len(e["negs"])))
                if negs:
                    ln = [logits_for(model, bank, e, k, qvec, qs) for k in negs]
                    loss = (
                        loss
                        + a.alpha
                        * torch.stack([bce(x, torch.zeros_like(x)) for x in ln]).mean()
                    )
                    scores = torch.stack([vscore_t(lp)] + [vscore_t(x) for x in ln])
                    loss = loss - a.beta * torch.log_softmax(scores, 0)[0]
            loss = loss / len(batch)
            loss.backward()
            opt.step()
            total += float(loss) * len(batch)
        sched.step()
        m = evaluate(model, va, bank, 0.5)
        history.append({"epoch": ep, "loss": total / len(tr), **m})
        print(f"epoch {ep:>2} loss {total / len(tr):.4f} val r1@0.5 {m['r1@0.5']:.3f} map {m['map']:.3f} "
              f"v@1 {m['v@1']:.3f}", flush=True)  # fmt: skip
        if m["map"] + m["v@1"] > best:
            best, best_state = (
                m["map"] + m["v@1"],
                {k: v.clone() for k, v in model.state_dict().items()},
            )
    model.load_state_dict(best_state)
    by_delta = {d: evaluate(model, va, bank, d) for d in DELTAS}
    delta = max(DELTAS, key=lambda d: by_delta[d]["map"])
    sha = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    meta = {
        "version": a.name, "k": a.k, "hidden": a.hidden, "bge_dim": 384, "delta": delta,
        "sources": a.sources, "n_train": len(tr), "n_val": len(va), "val": by_delta[delta],
        "val_by_delta": {str(k): v for k, v in by_delta.items()}, "history": history,
        "git": sha.stdout.strip(), "args": vars(a),
    }  # fmt: skip
    tempo.save(tempo.WEIGHTS_DIR / f"{a.name}.npz", model.export(), meta)
    print(
        json.dumps(
            {k: meta[k] for k in ("version", "delta", "val", "n_train", "n_val")}
        )
    )


if __name__ == "__main__":
    main()
