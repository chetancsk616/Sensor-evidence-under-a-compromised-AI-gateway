"""Average the per-repeat results and write results/summary.md."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from common import CONTEXTS, context_name

OUT = Path(__file__).resolve().parent / "results"


def load(ctx: str) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(OUT.glob(f"{ctx}_*.json"))]


def stat(values) -> str:
    v = np.array([x for x in values if x is not None and not np.isnan(x)], dtype=float)
    return "–" if len(v) == 0 else f"{v.mean():.3f} ({v.min():.3f}–{v.max():.3f})"


def table(header, rows):
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + \
           ["| " + " | ".join(str(c) for c in r) + " |" for r in rows] + [""]


def main() -> None:
    L = ["# Screening results on held-out repeats", "",
         "Mean (lowest–highest) over the repeats. Generated traffic from the compiled firmware; the "
         "workload is invented.", ""]
    for arch, fresh in CONTEXTS:
        ctx = context_name(arch, fresh)
        runs = load(ctx)
        if not runs:
            continue
        c = [r["counts"] for r in runs]
        L += [f"## {ctx} ({len(runs)} repeats)", "",
              f"Threat requests per repeat: {np.mean([x['threat'] for x in c]):.0f}; accepted by the base rules: "
              f"{np.mean([x['accepted_threat'] for x in c]):.0f}; unsafe actuations without screening: "
              f"{np.mean([x['unsafe_accepted'] for x in c]):.0f}.", ""]
        names = list(runs[0]["detectors"])
        rows = []
        for n in names:
            a = [r["detectors"][n]["0.01"] for r in runs]
            five = [r["detectors"][n]["0.05"] for r in runs]
            rows.append([n, stat([x["fpr_benign"] for x in a]), stat([x["fpr_mixed"] for x in a]),
                         stat([x["detect_accepted"] for x in a]),
                         stat([x["unsafe_caught"] / x["unsafe_total"] if x["unsafe_total"] else None for x in a]),
                         stat([r["detectors"][n].get("auroc_accepted") for r in runs]),
                         stat([x["evasion"] for x in a]), stat([x["fpr_shift"] for x in a]),
                         stat([x["limit_detect"] for x in a]), stat([x["detect_accepted"] for x in five])])
        L += ["### Detectors (α = 0.01 unless stated)", ""] + table(
            ["Method", "False vetoes", "False vetoes among threats", "Accepted threats detected", "Unsafe actuations stopped", "AUROC",
             "Evaded", "False vetoes, slower network", "Held-from-start detected", "Detected at α = 0.05"], rows)
        labels = sorted({k for r in runs for k in r["detectors"]["CAMS"]["0.01"]["accepted_by_label"]})
        if labels:
            rows = []
            for n in names:
                row = [n]
                for lab in labels:
                    hit = [r["detectors"][n]["0.01"]["accepted_by_label"].get(lab) for r in runs]
                    hit = [h for h in hit if h]
                    tot = sum(h[1] for h in hit)
                    row.append(f"{sum(h[0] for h in hit) / tot:.3f} ({tot})" if tot else "–")
                rows.append(row)
            L += ["### Detection by threat, accepted requests only (pooled; count in brackets)", ""] + table(
                ["Method", *labels], rows)
        cls = [k for k in runs[0]["classification"] if k != "mask"]
        L += ["### Threat classification", ""] + table(
            ["Classifier", "Macro F1", "Accuracy"],
            [[k, stat([r["classification"][k]["macro_f1"] for r in runs]),
              stat([r["classification"][k]["accuracy"] for r in runs])] for k in cls])
        classes = sorted({k for r in runs for k in r["classification"]["logistic regression, masked (CAMS)"]["per_class"]})
        L += ["Per class F1 of the deployed classifier:", ""] + table(
            ["Class", "F1"], [[k, stat([r["classification"]["logistic regression, masked (CAMS)"]["per_class"].get(k)
                                       for r in runs])] for k in classes])
    (OUT / "summary.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
