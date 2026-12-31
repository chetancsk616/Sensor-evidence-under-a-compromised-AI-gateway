"""How do the invented link delays compare with measured ones?

    python explore_datasets.py        reads ml/datasets (downloaded, not in git), writes results/datasets.md

The screen judges "how late is this message, above the smallest delay seen so far (which may grow by
1 ms per 10 s)". The same quantity is computed here for measured traces and for the generated data.

Sources (both CC BY 4.0):
  EdgeSec benchmark, H. Rakshit, 2026, https://doi.org/10.5281/zenodo.23757358  (datasets/edgesec/x)
  Roundtrip times in networked telerobots, 2025, https://doi.org/10.5281/zenodo.14967644
                                                                       (datasets/telerobot_rtt/x)
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from common import FEATURES, Model

HERE = Path(__file__).resolve().parent
DATA = HERE / "datasets"
DRIFT_MS_PER_MS = 1e-4  # as in screen.h


def lateness(delay: np.ndarray, t_ms: np.ndarray) -> np.ndarray:
    """What the firmware would compute: delay above the drifting smallest delay seen before."""
    out = np.zeros(len(delay))
    best, at = None, 0.0
    for i, (d, t) in enumerate(zip(delay, t_ms)):
        floor = None if best is None else best + (t - at) * DRIFT_MS_PER_MS
        out[i] = 0.0 if floor is None else max(0.0, d - floor)
        if floor is None or d <= floor:
            best, at = d, t
    return out


def edgesec() -> dict[str, list[np.ndarray]]:
    groups: dict[str, list[np.ndarray]] = {}
    files = sorted((DATA / "edgesec" / "x").glob("*/01_datasets/01_Raw_Data/Day-*/*_Server_Day-*.csv"))
    for path in files:
        d = pd.read_csv(path)
        d = d[d.sendts_ms > 1e12]  # earlier rows carry device uptime: the clock was not yet set
        name = {"Baseline": "1 m from access point", "Noise": "busy hotspot", "Distance": "weak signal",
                "Stress": "repeated power cuts"}[path.name.split("_")[0]]
        # one clock estimate per boot, as the screen keeps one per node boot
        boot = (d.seq.diff() < 0).cumsum()
        for _, part in d.groupby(boot):
            if len(part) > 1:
                groups.setdefault(f"EdgeSec ESP32 over Wi-Fi, {name} (one way)", []).append(
                    lateness((part.recvts_ms - part.sendts_ms).to_numpy(float), part.recvts_ms.to_numpy(float)))
    return groups


def telerobot() -> dict[str, list[np.ndarray]]:
    groups: dict[str, list[np.ndarray]] = {}
    root = DATA / "telerobot_rtt" / "x"
    for meta in sorted(root.glob("*_metadata.txt")):
        info = dict(line.split(": ", 1) for line in meta.read_text(encoding="utf-8", errors="replace").splitlines()
                    if ": " in line)
        if info.get("Class", "").startswith("sim") or int(re.sub(r"\D", "", info["Density (bytes)"])) > 1024:
            continue  # real measurements of small messages only
        path = meta.with_name(meta.name.replace("_metadata.txt", ".csv"))
        first = path.read_text(encoding="utf-8", errors="replace").split("\n", 1)[0]
        d = pd.read_csv(path, sep=";" if ";" in first else ",", header=None if first[:1].isdigit() else 0)
        rtt = pd.to_numeric(d.iloc[:, -1], errors="coerce").dropna().to_numpy(float)
        if info.get("Time units", "ms").strip() != "ms" or len(rtt) < 100:
            continue
        where = "same machine" if info["Network"].startswith("00") else "across a network"
        groups.setdefault(f"Telerobot, small messages, {where} (round trip)", []).append(
            lateness(rtt, np.cumsum(rtt)))
    return groups


def generated() -> dict[str, list[np.ndarray]]:
    out = {}
    for ctx in ("CF2",):
        d = pd.concat(pd.read_csv(p) for p in sorted((HERE / "data").glob(f"{ctx}_benign_test_[5-9].csv")))
        d = d[d.reason == "OK"]
        out["Generated here: operator command"] = [d.cmd_late.to_numpy(float)]
        out["Generated here: sensor reading"] = [d.ev_late.to_numpy(float)]
    return out


def alone_threshold(model: Model, feature: str) -> float:
    """The smallest value of one feature whose surprisal alone exceeds the veto threshold."""
    j = FEATURES.index(feature)
    t, beta = model.upper[j], model.tail_beta[j]
    for k in range(t.n):
        if t.s[k] > model.tau:
            return float(t.at[k])
    return float(t.at[t.n - 1] + (model.tau - t.s[t.n - 1]) * beta + 1)


def main() -> None:
    groups = {**generated(), **edgesec(), **telerobot()}
    limits = {}
    for fresh in (2, 3):
        m = Model.from_buffer_copy((HERE / "models" / f"CF{fresh}_5.bin").read_bytes())
        limits[f"F{fresh}"] = {f: alone_threshold(m, f) for f in ("cmd_late", "ev_late")}
    L = ["# Measured delays beside the generated ones", "",
         "Lateness: delay above the smallest seen so far (growing 1 ms per 10 s), per boot or session, in ms. "
         "Round-trip data cannot be split into one-way delays.", "",
         "| Source | Messages | Sessions | Median | 95% | 99% | 99.9% | Above the F2 limit alone |",
         "|---|---|---|---|---|---|---|---|"]
    limit = limits["F2"]["ev_late"]
    rows = []
    for name, parts in groups.items():
        v = np.concatenate(parts)
        q = np.percentile(v, (50, 95, 99, 99.9))
        rows.append({"source": name, "messages": len(v), "sessions": len(parts), "quantiles_ms": list(map(float, q)),
                     "above_limit": float(np.mean(v >= limit))})
        L.append(f"| {name} | {len(v):,} | {len(parts)} | " + " | ".join(f"{x:.0f}" for x in q)
                 + f" | {100 * np.mean(v >= limit):.2f}% |")
    (HERE / "results" / "datasets.json").write_text(json.dumps({"limits": limits, "rows": rows}, indent=1))
    L += ["", "Lateness at which one feature alone exceeds the veto threshold (ms): "
          + "; ".join(f"{k}: command {v['cmd_late']:.0f}, reading {v['ev_late']:.0f}" for k, v in limits.items())
          + f". The last column uses {limit:.0f} ms.", ""]
    (HERE / "results" / "datasets.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
