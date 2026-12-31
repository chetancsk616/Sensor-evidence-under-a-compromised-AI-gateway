"""CAMS: fitting, scoring and export. The scoring here mirrors components/core/src/screen.c in
single precision; closedloop.py checks that the two agree on the same requests."""
from __future__ import annotations

import ctypes
import math

import numpy as np

from common import (BINS, CLASSES, FEATURES, N_CLASSES, N_FEATURES, N_INPUTS, N_REASONS, N_UP, NAME_ONLY, REASONS,
                    Model, Steps)

CMD_UNAUTH = {"BAD_FORM", "BAD_CMD_TAG", "BAD_CMD_FIELDS", "NOT_READY"}
EV_UNAUTH = {"BAD_EV_TAG", "BAD_EV_FIELDS", "WRONG_NODE"}


def fit_upper(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Steps of s(u) = -ln((1 + #{x >= u}) / (n + 1)), at most BINS of them, the last one at the
    first value above every benign one."""
    x = np.sort(x.astype(np.float64))
    n = len(x)
    values = np.unique(x)
    s = -np.log((1 + n - np.searchsorted(x, values, side="left")) / (n + 1))
    if len(values) > BINS - 1:
        # spread the steps evenly in surprisal, which keeps resolution in the tail
        targets = np.linspace(s[0], s[-1], BINS - 1)
        keep = np.unique(np.clip(np.searchsorted(s, targets, side="left"), 0, len(s) - 1))
        keep = np.unique(np.concatenate([keep, [0, len(s) - 1]]))
        values, s = values[keep], s[keep]
    return np.append(values, values[-1] + 1.0), np.append(s, math.log(n + 1))


def tail_beta(x: np.ndarray) -> float:
    top = np.sort(x)[-max(1, math.ceil(0.05 * len(x))):]
    return float(max(1.0, np.mean(top - top[0])))


class Cams:
    def __init__(self, two_sided: tuple[int, ...] = tuple(range(N_UP, N_FEATURES)), top_k: int = 2,
                 tail: bool = True, drop: tuple[str, ...] = (), name_only: tuple[str, ...] = NAME_ONLY) -> None:
        self.two_sided, self.top_k, self.tail = two_sided, top_k, tail
        self.drop = tuple(FEATURES.index(f) for f in drop)  # ablation: features left out altogether
        self.name_only = tuple(FEATURES.index(f) for f in name_only)  # classifier inputs, not in the score
        self.tau = float("inf")

    def fit(self, X: np.ndarray) -> "Cams":
        self.upper = [fit_upper(X[:, j]) for j in range(N_FEATURES)]
        self.lower = [fit_upper(-X[:, j]) if j in self.two_sided else None for j in range(N_FEATURES)]
        self.beta = [np.float32(tail_beta(X[:, j])) if self.tail else np.float32(0) for j in range(N_FEATURES)]
        return self

    @staticmethod
    def _steps(table, u: np.ndarray, beta: np.float32) -> np.ndarray:
        at, s = table[0].astype(np.float32), table[1].astype(np.float32)
        k = np.searchsorted(at, u, side="right") - 1
        v = np.where(k >= 0, s[np.maximum(k, 0)], np.float32(0))
        if beta > 0:
            v = np.where(k == len(at) - 1, v + (u - at[-1]) / beta, v)
        return v.astype(np.float32)

    def surprisals(self, X: np.ndarray) -> np.ndarray:
        X = X.astype(np.float32)
        S = np.zeros_like(X)
        for j in range(N_FEATURES):
            v = self._steps(self.upper[j], X[:, j], self.beta[j])
            if self.lower[j] is not None:
                v = np.maximum(v, self._steps(self.lower[j], -X[:, j], self.beta[j]))
            S[:, j] = 0 if j in self.drop else v
        return S

    def score(self, X: np.ndarray) -> np.ndarray:
        counted = self.surprisals(X)
        counted[:, list(self.name_only)] = 0
        top = -np.sort(-counted, axis=1)[:, : self.top_k]
        total = np.zeros(len(X), dtype=np.float32)
        for i in range(top.shape[1]):  # same order of additions as the firmware
            total = total + top[:, i]
        return total

    def export(self, weight: np.ndarray, bias: np.ndarray, mask: dict[str, set[str]]) -> Model:
        m = Model()
        for j in range(N_FEATURES):
            for table, source in ((m.upper[j], self.upper[j]), (m.lower[j], self.lower[j])):
                if source is None:
                    continue
                table.n = len(source[0])
                table.at[: table.n] = [float(np.float32(v)) for v in source[0]]
                table.s[: table.n] = [float(np.float32(v)) for v in source[1]]
            m.tail_beta[j] = float(self.beta[j])
        m.two_sided = sum(1 << j for j in self.two_sided)
        m.name_only = sum(1 << j for j in self.name_only)
        m.top_k = self.top_k
        m.tau = float(self.tau)
        for c in range(N_CLASSES):
            m.bias[c] = float(bias[c])
            m.weight[c][:] = [float(v) for v in weight[c]]
        for r, name in enumerate(REASONS[:N_REASONS]):  # later codes are not inputs of the models
            m.mask[r] = sum(1 << CLASSES.index(c) for c in mask.get(name, ()))
        return m


def conformal_threshold(calibration_scores: np.ndarray, alpha: float) -> float:
    """Split conformal: the ceil((n+1)(1-alpha))-th smallest score; veto if score > it."""
    s = np.sort(calibration_scores)
    k = math.ceil((len(s) + 1) * (1 - alpha))
    return float("inf") if k > len(s) else float(s[k - 1])


def classifier_inputs(S: np.ndarray, reasons: np.ndarray, arch: str) -> np.ndarray:
    """The inputs classify() builds in the firmware. The two flags follow from the reason."""
    X = np.zeros((len(S), N_INPUTS), dtype=np.float32)
    X[:, :N_FEATURES] = S
    X[:, N_FEATURES] = np.isin(reasons, list(CMD_UNAUTH))
    X[:, N_FEATURES + 1] = np.isin(reasons, list(EV_UNAUTH))
    for r, name in enumerate(REASONS[:N_REASONS]):
        X[:, N_FEATURES + 2 + r] = reasons == name
    assert N_FEATURES + 2 + N_REASONS <= N_INPUTS
    return X


def masked_choice(z: np.ndarray, reasons: np.ndarray, mask: dict[str, set[str]]) -> np.ndarray:
    allowed = np.zeros((len(z), N_CLASSES), dtype=bool)
    for name in np.unique(reasons):
        classes = mask.get(name)
        columns = [CLASSES.index(c) for c in classes] if classes else range(N_CLASSES)
        allowed[np.ix_(reasons == name, list(columns))] = True
    return np.where(allowed, z, -np.inf).argmax(axis=1)


def c_header(model: Model, name: str) -> str:
    raw = bytes(model)
    words = (ctypes.c_uint32 * (len(raw) // 4)).from_buffer_copy(raw)
    body = ",".join(f"0x{w:08x}u" for w in words)
    return f"static const uint32_t {name}[{len(words)}] = {{{body}}};\n"
