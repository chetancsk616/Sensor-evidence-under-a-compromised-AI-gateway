"""ECOD, the published method closest to the screen's score, on the same held-out data.

    python compare_ecod.py            reads ml/data, writes results/ecod.json; changes nothing else

ECOD: Li, Zhao, Hu, Botta, Ionescu and Chen, Algorithm 1 (https://arxiv.org/abs/2201.00382): per feature,
the negative log of the left and right empirical tail probabilities; each point is scored by the largest
of three sums over features (all left, all right, chosen by skewness). One change: (1 + count)/(n + 1)
in place of count/n, so that a value never seen in fitting stays finite. It gets the same seven features
and the same conformal calibration as every method in evaluate.py, and was added after those results had
been seen.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np

import evaluate
from cams import Cams


class Ecod:
    def fit(self, X):
        X = X[:, evaluate.SCORED].astype(np.float64)
        self.sorted = [np.sort(X[:, j]) for j in range(X.shape[1])]
        c = X - X.mean(0)
        sd = X.std(0, ddof=1)
        self.skew = np.where(sd > 0, (c ** 3).mean(0) / np.where(sd > 0, sd, 1) ** 3, 0.0)
        return self

    def score(self, X):
        X = X[:, evaluate.SCORED].astype(np.float64)
        n = len(self.sorted[0])
        left = np.stack([-np.log((1 + np.searchsorted(s, X[:, j], "right")) / (n + 1))
                         for j, s in enumerate(self.sorted)], 1)
        right = np.stack([-np.log((1 + n - np.searchsorted(s, X[:, j], "left")) / (n + 1))
                          for j, s in enumerate(self.sorted)], 1)
        chosen = np.where(self.skew < 0, left, right)
        return np.max([left.sum(1), right.sum(1), chosen.sum(1)], axis=0)


def main() -> None:
    evaluate.detectors = lambda seed: {"CAMS": Cams(), "ECOD": Ecod()}
    out = {}
    with tempfile.TemporaryDirectory() as scratch:  # the fitted models are written here and thrown away
        evaluate.MODELS = Path(scratch)
        for arch, fresh in evaluate.CONTEXTS:
            for k in evaluate.REPEATS:
                r = evaluate.run_context(arch, fresh, k)
                ctx = r["context"]
                stored = json.loads((evaluate.OUT / f"{ctx}_{k}.json").read_text())["detectors"]["CAMS"]["0.01"]
                again = r["detectors"]["CAMS"]["0.01"]
                for key in ("fpr_benign", "fpr_mixed", "detect_accepted", "fpr_shift"):
                    if stored[key] != again[key]:  # the comparison must be on the very same data
                        raise SystemExit(f"{ctx} #{k}: CAMS {key} {again[key]} differs from stored {stored[key]}")
                out[f"{ctx}_{k}"] = r["detectors"]["ECOD"]
                print(f"{ctx} #{k}: ECOD caught {r['detectors']['ECOD']['0.01']['detect_accepted']:.3f}, "
                      f"CAMS {again['detect_accepted']:.3f}", flush=True)
    (evaluate.OUT / "ecod.json").write_text(json.dumps(out, indent=1))
    print("DONE")


if __name__ == "__main__":
    main()
