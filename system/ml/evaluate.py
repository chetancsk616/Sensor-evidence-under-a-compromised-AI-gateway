"""Fit CAMS and the comparison methods and measure them on the generated traffic (SPEC_ML.md).

    python evaluate.py            reads ml/data, writes ml/results/*.json and ml/models/*.bin
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.covariance import EmpiricalCovariance
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, roc_auc_score
from sklearn.neighbors import LocalOutlierFactor, NearestNeighbors
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.svm import OneClassSVM

from cams import Cams, classifier_inputs, conformal_threshold, masked_choice
from common import (CLASSES, CONTEXTS, FEATURES, N_CLASSES, N_UP, NAME_ONLY, REASONS, STUDY_REASONS,
                    context_name)

HERE = Path(__file__).resolve().parent
DATA, OUT, MODELS = HERE / "data", HERE / "results", HERE / "models"
ALPHAS = (0.01, 0.05)
REPEATS = range(5, 10)  # earlier repeats shaped the method (SPEC_ML.md, amendments 2 and 4)
# every comparison method judges a request from the same features as CAMS
SCORED = [j for j, f in enumerate(FEATURES) if f not in NAME_ONLY]


def load(context: str, split: str, k: int) -> pd.DataFrame:
    return pd.read_csv(DATA / f"{context}_{split}_{k}.csv", keep_default_na=False)


def matrix(d: pd.DataFrame) -> np.ndarray:
    return d[list(FEATURES)].to_numpy(dtype=np.float32)


def signed_log(X):
    X = X[:, SCORED]
    return np.sign(X) * np.log1p(np.abs(X))


# ------------------------------------------------------------------------------------ detectors
class Scaled:
    """Comparison methods get log-compressed, standardised features: delays span five decades (the
    lead can be negative, so the logarithm keeps the sign)."""

    def __init__(self, inner, subsample: int | None = None, seed: int = 0) -> None:
        self.inner, self.subsample, self.seed = inner, subsample, seed

    def prepare(self, X):
        return self.scaler.transform(signed_log(X))

    def fit(self, X):
        self.scaler = StandardScaler().fit(signed_log(X))
        Z = self.prepare(X)
        if self.subsample and len(Z) > self.subsample:
            Z = Z[np.random.default_rng(self.seed).choice(len(Z), self.subsample, replace=False)]
        self.inner.fit(Z)
        return self


class IForest(Scaled):
    def score(self, X):
        return -self.inner.score_samples(self.prepare(X))


class OcSvm(Scaled):
    def score(self, X):
        return -self.inner.decision_function(self.prepare(X))


class Lof(Scaled):
    def score(self, X):
        return -self.inner.score_samples(self.prepare(X))


class Maha(Scaled):
    def score(self, X):
        return self.inner.mahalanobis(self.prepare(X))


class Knn(Scaled):
    def score(self, X):
        return self.inner.kneighbors(self.prepare(X))[0][:, -1]


class AutoEncoder(Scaled):
    def fit(self, X):
        self.scaler = StandardScaler().fit(signed_log(X))
        Z = self.prepare(X)
        self.inner.fit(Z, Z)
        return self

    def score(self, X):
        Z = self.prepare(X)
        return ((self.inner.predict(Z) - Z) ** 2).mean(axis=1)


class HandRules:
    """Limits a careful engineer might set from knowledge of the workload; not fitted."""
    LIMITS = {"cmd_late": 1000, "ev_late": 1000, "chal_age": 1500, "dup_cmd": 1,
              "ev_back": 1, "lead": 100}

    def fit(self, X):
        return self

    def score(self, X):
        return np.max(np.stack([X[:, FEATURES.index(f)] / v for f, v in self.LIMITS.items()]), axis=0)


def detectors(seed: int) -> dict:
    return {
        "CAMS": Cams(),
        "CAMS, no tail": Cams(tail=False),
        "CAMS, sum of all": Cams(top_k=len(FEATURES)),
        "CAMS, all two-sided": Cams(two_sided=tuple(range(len(FEATURES)))),
        "CAMS, without lead": Cams(drop=("lead",)),
        "CAMS, history in score": Cams(name_only=()),
        "hand rules": HandRules(),
        "isolation forest": IForest(IsolationForest(n_estimators=200, random_state=seed)),
        "one-class SVM": OcSvm(OneClassSVM(nu=0.01, gamma="scale"), subsample=5000, seed=seed),
        "local outlier factor": Lof(LocalOutlierFactor(n_neighbors=35, novelty=True), subsample=8000, seed=seed),
        "Mahalanobis": Maha(EmpiricalCovariance()),
        "k-nearest neighbour": Knn(NearestNeighbors(n_neighbors=5), subsample=8000, seed=seed),
        "autoencoder": AutoEncoder(MLPRegressor(hidden_layer_sizes=(8, 3, 8), max_iter=200, random_state=seed)),
    }


def evasion(det, tau: float, X: np.ndarray, rng: np.random.Generator, tries: int = 300) -> float:
    """Share of detected requests that some non-negative increase of gateway-controlled features
    takes under the threshold."""
    if len(X) == 0:
        return float("nan")
    X = X[rng.choice(len(X), min(200, len(X)), replace=False)]
    ms = [FEATURES.index(f) for f in ("cmd_late", "ev_late", "chal_age", "lead")]
    evaded = 0
    for x in X:
        P = np.repeat(x[None, :], tries, axis=0)
        chosen = np.zeros((tries, N_UP), dtype=bool)
        for i in range(tries):
            chosen[i, rng.choice(N_UP, rng.integers(1, 5), replace=False)] = True
        for j in range(N_UP):
            add = (np.round(np.exp(rng.uniform(0, np.log(1e5), tries))) if j in ms
                   else rng.integers(1, 21, tries).astype(float))
            P[:, j] += np.where(chosen[:, j], add, 0)
        evaded += bool((det.score(P.astype(np.float32)) <= tau).any())
    return evaded / len(X)


def run_context(arch: str, fresh: int, k: int) -> dict:
    ctx = context_name(arch, fresh)
    rng = np.random.default_rng(1000 * k + fresh + ord(arch))
    fit, calib = load(ctx, "fit", k), load(ctx, "calib", k)
    test_benign, mixed = load(ctx, "benign_test", k), load(ctx, "mixed_test", k)
    shift, limit = load(ctx, "shift_test", k), load(ctx, "limit_test", k)
    threat = mixed[mixed.label != "benign"]
    # a veto changes something only where the base rules accept
    open_threat = threat[threat.accepted == 1]
    open_benign = mixed[(mixed.label == "benign") & (mixed.accepted == 1)]
    out = {"context": ctx, "repeat": k, "detectors": {},
           "counts": {"threat": len(threat), "accepted_threat": len(open_threat),
                      "unsafe_accepted": int(mixed.unsafe.sum()),
                      "by_label": dict(Counter(mixed.label)),
                      "accepted_by_label": dict(Counter(mixed[mixed.accepted == 1].label))}}
    fitted = {}
    for name, det in detectors(k).items():
        det.fit(matrix(fit))
        cal = det.score(matrix(calib))
        row = {}
        scores = {key: det.score(matrix(d)) for key, d in
                  (("benign", test_benign), ("threat", threat), ("open", open_threat), ("open_benign", open_benign),
                   ("shift", shift), ("limit", limit[limit.label == "constant_delay"]))}
        if len(open_threat) and len(open_benign):
            y = np.r_[np.zeros(len(open_benign)), np.ones(len(open_threat))]
            row["auroc_accepted"] = float(roc_auc_score(y, np.r_[scores["open_benign"], scores["open"]]))
        for alpha in ALPHAS:
            tau = conformal_threshold(cal, alpha)
            r = {"fpr_benign": float(np.mean(scores["benign"] > tau)),
                 # good requests the base rules accept, in traffic that also carries threats
                 "fpr_mixed": float(np.mean(scores["open_benign"] > tau)),
                 "fpr_shift": float(np.mean(scores["shift"] > tau)),
                 "limit_detect": float(np.mean(scores["limit"] > tau)),
                 "detect_all": float(np.mean(scores["threat"] > tau)),
                 "detect_accepted": float(np.mean(scores["open"] > tau)) if len(open_threat) else None,
                 "unsafe_total": int(open_threat.unsafe.sum()),
                 "unsafe_caught": int(open_threat.unsafe.to_numpy()[scores["open"] > tau].sum()),
                 "by_label": {}, "accepted_by_label": {}}
            for label in sorted(set(threat.label)):
                r["by_label"][label] = float(np.mean(scores["threat"][threat.label.to_numpy() == label] > tau))
                sel = open_threat.label.to_numpy() == label
                if sel.sum():
                    r["accepted_by_label"][label] = [int((scores["open"][sel] > tau).sum()), int(sel.sum())]
            if alpha == 0.01:
                detected = matrix(open_threat)[scores["open"] > tau]
                r["evasion"] = evasion(det, tau, detected, rng)
                r["evasion_n"] = int(min(200, len(detected)))
            row[str(alpha)] = r
        out["detectors"][name] = row
        fitted[name] = (det, cal)
    out["classification"], model = classify(ctx, arch, k, fitted["CAMS"], mixed)
    MODELS.mkdir(exist_ok=True)
    (MODELS / f"{ctx}_{k}.bin").write_bytes(bytes(model))
    return out


# ------------------------------------------------------------------------------------ classifiers
def classify(ctx: str, arch: str, k: int, cams_fit, mixed: pd.DataFrame):
    cams, cal = cams_fit
    cams.tau = conformal_threshold(cal, 0.01)
    train, mask_data = load(ctx, "train", k), load(ctx, "mask", k)
    mask: dict[str, set] = {}
    for reason, label in zip(mask_data.reason, mask_data.label):
        mask.setdefault(reason, set()).add(label)
    y_train = np.array([CLASSES.index(x) for x in train.label])
    y_test = np.array([CLASSES.index(x) for x in mixed.label])
    present = sorted(set(y_train))
    r_train, r_test = train.reason.to_numpy(), mixed.reason.to_numpy()
    X_train = classifier_inputs(cams.surprisals(matrix(train)), r_train, arch)
    X_test = classifier_inputs(cams.surprisals(matrix(mixed)), r_test, arch)

    def one_hot_raw(d):
        onehot = np.stack([d.reason.to_numpy() == r for r in REASONS[:STUDY_REASONS]], axis=1)
        return np.c_[matrix(d), onehot]

    results = {}

    def report(name, pred):
        labels = sorted(set(y_test))
        results[name] = {"macro_f1": float(f1_score(y_test, pred, labels=labels, average="macro", zero_division=0)),
                         "accuracy": float(np.mean(pred == y_test)),
                         "per_class": {CLASSES[c]: float(v) for c, v in
                                       zip(labels, f1_score(y_test, pred, labels=labels, average=None, zero_division=0))}}

    majority = {r: Counter(y_train[r_train == r]).most_common(1)[0][0] for r in set(r_train)}
    report("reason lookup", np.array([majority.get(r, 0) for r in r_test]))

    # fitted on standardised inputs so the solver converges; the weights are then rewritten for the raw
    # inputs, which is what the firmware computes
    scaler = StandardScaler().fit(X_train)
    lr = LogisticRegression(max_iter=5000, class_weight="balanced", C=1.0).fit(scaler.transform(X_train), y_train)
    weight = np.zeros((N_CLASSES, X_train.shape[1]), dtype=np.float32)
    bias = np.full(N_CLASSES, -1e9, dtype=np.float32)
    weight[lr.classes_] = (lr.coef_ / scaler.scale_).astype(np.float32)
    bias[lr.classes_] = (lr.intercept_ - lr.coef_ @ (scaler.mean_ / scaler.scale_)).astype(np.float32)
    z = X_test @ weight.T + bias
    absent = [c for c in range(N_CLASSES) if c not in present]
    z[:, absent] = -1e12
    report("logistic regression", z.argmax(axis=1))
    report("logistic regression, masked (CAMS)", masked_choice(z, r_test, mask))

    for name, clf in (("random forest", RandomForestClassifier(n_estimators=200, class_weight="balanced",
                                                               random_state=k, n_jobs=-1)),
                      ("gradient boosting", HistGradientBoostingClassifier(class_weight="balanced", random_state=k))):
        clf.fit(one_hot_raw(train), y_train)
        p = np.full((len(mixed), N_CLASSES), -1e12)
        p[:, clf.classes_] = clf.predict_proba(one_hot_raw(mixed))
        report(name, p.argmax(axis=1))
        report(f"{name}, masked", masked_choice(p, r_test, mask))
    results["mask"] = {r: sorted(v) for r, v in mask.items()}
    model = cams.export(weight, bias, mask)
    return results, model


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for arch, fresh in CONTEXTS:
        for k in REPEATS:
            res = run_context(arch, fresh, k)
            (OUT / f"{res['context']}_{k}.json").write_text(json.dumps(res, indent=1))
            c = res["detectors"]["CAMS"]["0.01"]
            print(f"{res['context']} #{k}: CAMS fpr {c['fpr_benign']:.4f}, accepted threats detected "
                  f"{c['detect_accepted']}, evasion {c['evasion']}, "
                  f"F1 {res['classification']['logistic regression, masked (CAMS)']['macro_f1']:.3f}", flush=True)
    print("DONE")


if __name__ == "__main__":
    main()
