"""Analyse one batch directory produced by run_batch.py, following PREREG.md.

The unit of analysis is the RUN (one independent 30 s recording), not the sample:
pooling samples would be pseudo-replication. Per-run metrics are compared between a
baseline condition and every other condition with a two-sided Mann-Whitney U test
(Holm-corrected within each metric) plus Cliff's delta. Practical thresholds from
PREREG.md decide the flags; p-values alone do not.

  python analyze.py runs/<batch> [--baseline wifi_idle]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from scipy import stats

# Practical thresholds (see PREREG.md; edit there BEFORE the first batch, then mirror here).
P1_P99_RATIO = 2.0      # median p99 OR p99.9 interval >= 2x baseline
P3_STD_RATIO = 2.0      # median raw std >= 2x baseline (denominator floored at P3_STD_FLOOR)
P3_STD_FLOOR = 0.5      # LSB


def parse_run(path: Path) -> dict:
    meta, d, v, s = {}, [], [], []
    for line in path.read_text().splitlines():
        if line.startswith("#"):
            if "=" in line:
                k, val = line[1:].strip().split("=", 1)
                meta[k.strip()] = val.strip()
        elif line and not line.startswith("delta_us"):
            a, b, c = line.split(",")
            d.append(int(a))
            v.append(int(b))
            s.append(int(c))
    return {"meta": meta, "d": np.array(d), "v": np.array(v), "s": np.array(s)}


def run_metrics(run: dict) -> dict:
    rate = int(run["meta"]["rate"])
    period = 1e6 / rate
    d = run["d"][1:].astype(float)             # first delta is 0 by construction
    ok = (run["s"] & 1) == 0
    v = run["v"][ok].astype(float)
    return {
        "p50_us": float(np.percentile(d, 50)),
        "p99_us": float(np.percentile(d, 99)),
        "max_us": float(d.max()),
        "p99_ratio": float(np.percentile(d, 99) / period),
        "p999_ratio": float(np.percentile(d, 99.9) / period),
        "late_frac": float(np.mean(d > 2 * period)),
        "fail_rate": float(np.mean((run["s"] & 1) == 1)),
        "sat_count": float(np.sum((run["s"] & 2) == 2)),
        "raw_mean": float(v.mean()) if v.size else float("nan"),
        "raw_std": float(v.std(ddof=1)) if v.size > 1 else float("nan"),
    }


def cliffs_delta(x: np.ndarray, y: np.ndarray) -> float:
    diff = x[:, None] - y[None, :]
    return float((np.sum(diff > 0) - np.sum(diff < 0)) / diff.size)


def mwu_p(x: np.ndarray, y: np.ndarray) -> float:
    if np.ptp(np.concatenate([x, y])) == 0:
        return 1.0
    return float(stats.mannwhitneyu(x, y, alternative="two-sided").pvalue)


def holm(pvals: list[float]) -> list[float]:
    m = len(pvals)
    order = np.argsort(pvals)
    adj = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, (m - rank) * pvals[idx])
        adj[idx] = min(1.0, running)
    return list(adj)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("batch_dir")
    ap.add_argument("--baseline", default="wifi_idle")
    a = ap.parse_args()

    bdir = Path(a.batch_dir)
    by_cond: dict[str, list[dict]] = {}
    adc = rate = None
    for f in sorted(bdir.glob("*__*.csv")):
        run = parse_run(f)
        cond = run["meta"]["condition"]
        adc, rate = run["meta"]["adc"], run["meta"]["rate"]
        by_cond.setdefault(cond, []).append(run_metrics(run))
    if a.baseline not in by_cond:
        sys.exit(f"baseline '{a.baseline}' not found; have {list(by_cond)}")

    def col(cond: str, key: str) -> np.ndarray:
        return np.array([m[key] for m in by_cond[cond]])

    out = [f"# Batch {bdir.name}", f"ADC: {adc}, rate: {rate} Hz, baseline: {a.baseline}", ""]
    out.append("## Per-condition summary (medians over runs)")
    out.append("| condition | runs | p99 interval (us) | p99/period | p99.9/period | late frac | max fail rate | raw std (LSB) |")
    out.append("|---|---|---|---|---|---|---|---|")
    for c, ms in by_cond.items():
        out.append(f"| {c} | {len(ms)} | {np.median(col(c,'p99_us')):.0f} | {np.median(col(c,'p99_ratio')):.2f} | "
                   f"{np.median(col(c,'p999_ratio')):.2f} | "
                   f"{np.median(col(c,'late_frac')):.4f} | {np.max(col(c,'fail_rate')):.4f} | "
                   f"{np.median(col(c,'raw_std')):.2f} |")

    metrics = ["p99_ratio", "p999_ratio", "late_frac", "fail_rate", "raw_std"]
    others = [c for c in by_cond if c != a.baseline]
    raw_p = {m: [mwu_p(col(a.baseline, m), col(c, m)) for c in others] for m in metrics}
    adj_p = {m: holm(raw_p[m]) for m in metrics}

    out += ["", "## Comparison against baseline",
            "| condition | metric | p (Holm) | Cliff's delta | median base | median cond |",
            "|---|---|---|---|---|---|"]
    for i, c in enumerate(others):
        for m in metrics:
            out.append(f"| {c} | {m} | {adj_p[m][i]:.4f} | {cliffs_delta(col(a.baseline, m), col(c, m)):+.2f} | "
                       f"{np.median(col(a.baseline, m)):.4g} | {np.median(col(c, m)):.4g} |")

    out += ["", "## Practical-threshold flags (PREREG.md)"]
    base_p99 = np.median(col(a.baseline, "p99_ratio"))
    base_p999 = np.median(col(a.baseline, "p999_ratio"))
    base_fail = np.max(col(a.baseline, "fail_rate"))
    base_std = max(np.median(col(a.baseline, "raw_std")), P3_STD_FLOOR)
    any_flag = False
    for c in others:
        flags = []
        if (np.median(col(c, "p99_ratio")) >= P1_P99_RATIO * base_p99
                or np.median(col(c, "p999_ratio")) >= P1_P99_RATIO * base_p999):
            flags.append("P1 timing (p99 or p99.9 >= 2x baseline)")
        if np.max(col(c, "fail_rate")) > 0 and base_fail == 0:
            flags.append("P2 read failures (baseline had none)")
        if np.median(col(c, "raw_std")) >= P3_STD_RATIO * base_std:
            flags.append("P3 value noise (std >= 2x baseline)")
        any_flag |= bool(flags)
        out.append(f"- **{c}**: " + ("; ".join(flags) if flags else "no flag"))

    out += ["", f"Overall: {'at least one practical flag raised' if any_flag else 'no practical flag raised'} "
                f"for {adc}. Interpret with the decision rules in PREREG.md "
                "(ADC2 flags are the positive control, not a finding)."]

    text = "\n".join(out)
    print(text)
    (bdir / "report.md").write_text(text + "\n")


if __name__ == "__main__":
    main()
