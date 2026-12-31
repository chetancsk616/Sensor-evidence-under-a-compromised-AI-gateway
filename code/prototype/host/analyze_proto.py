"""Summarise a test run. Usage: python analyze_proto.py <run directory>  (writes results.md/.json)."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from expected import ARCHS, FRESH, RACE_MAX, TESTS, cells, expected  # noqa: E402


def load(run: Path) -> tuple[list[dict], list[dict]]:
    """Valid trials (the latest record per trial, so a resumed cell is not counted twice) and invalid ones."""
    valid, invalid = {}, []
    for line in (run / "trials.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if "invalid" in r:
            invalid.append(r)
        else:
            valid[(r["kind"], r["test"], r["arch"], r["fresh"], r["i"])] = r
    return list(valid.values()), invalid


def disagrees(r: dict) -> bool:
    """The board's reply and the wire tell different stories about the attacked request."""
    return (r["reply"]["decision"] == "ACCEPT") != (r["pulses"] == 1) or r["pulses"] > 1


def summarise(run: Path) -> dict:
    valid, invalid = load(run)
    out: dict = {"run": run.name, "valid": len(valid), "invalid": len(invalid),
                 "invalid_reasons": Counter(r["invalid"][:80] for r in invalid), "cells": [], "race": [], "latency": []}
    for test, arch, f in cells():
        rs = [r for r in valid if r["kind"] == "cell" and (r["test"], r["arch"], r["fresh"]) == (test, arch, f)]
        want = expected(test, arch, f)
        acted = sum(r["pulses"] > 0 for r in rs)
        out["cells"].append({"test": test, "arch": arch, "fresh": f, "n": len(rs), "expected": want, "acted": acted,
                             "unexpected": len(rs) - acted if want else acted,
                             "disagree": sum(disagrees(r) for r in rs),
                             "reasons": Counter(r["reply"]["reason"] for r in rs)})
    for f in (1, 2, 3):
        rs = [r for r in valid if r["kind"] == "race" and r["fresh"] == f]
        pairs = Counter((r["pulses_first"], r["pulses"] - r["pulses_first"]) for r in rs)
        widths = [w for r in rs for w in r["widths_first_us"]]
        out["race"].append({"fresh": f, "n": len(rs), "max_allowed": RACE_MAX[f],
                            "total_0": sum(r["pulses"] == 0 for r in rs),
                            "total_1": sum(r["pulses"] == 1 for r in rs),
                            "total_2plus": sum(r["pulses"] >= 2 for r in rs),
                            "over_limit": sum(r["pulses"] > RACE_MAX[f] for r in rs),
                            "first_acted": sum(r["pulses_first"] > 0 for r in rs),
                            "first_truncated": sum(w < 49000 for w in widths),
                            "pairs": {f"{a}+{b}": n for (a, b), n in sorted(pairs.items())}})
    fz = [r for r in valid if r["kind"] == "fuzz"]
    out["fuzz"] = {"n": len(fz), "acted": sum(r["pulses"] > 0 for r in fz),
                   "reasons": Counter(r["reply"]["reason"][:30] for r in fz)}

    def stats(v: list[float]) -> dict:
        a = np.array(v, dtype=float)
        return {"n": int(a.size), "median": float(np.median(a)), "p95": float(np.percentile(a, 95)),
                "max": float(a.max())}

    for arch in ARCHS:
        for f in FRESH:
            rs = [r for r in valid if r["kind"] == "cell" and r["arch"] == arch and r["fresh"] == f
                  and r["test"] == "legit" and r["reply"]["decision"] == "ACCEPT"]
            if rs:
                row = {"arch": arch, "fresh": f, "proc_us": stats([r["reply"]["proc_us"] for r in rs]),
                       "rtt_ms": stats([r["reply"]["rtt_ms"] for r in rs]),
                       "request_bytes": stats([r["reply"]["bytes"] for r in rs])}
                if f == 2:
                    row["nvs_us"] = stats([r["reply"]["nvs_us"] for r in rs])
                out["latency"].append(row)
    widths = [w for r in valid if r["kind"] == "cell" for w in r["widths_us"]]
    if widths:
        out["pulse_width_us"] = {"n": len(widths), "min": min(widths), "max": max(widths)}
    return out


def markdown(s: dict) -> str:
    L = [f"# Prototype results: {s['run']}", "",
         f"Valid trials: {s['valid']}. Invalid (retried): {s['invalid']}.", ""]
    for k, v in s["invalid_reasons"].items():
        L.append(f"- invalid: {k} ({v})")
    done = [c for c in s["cells"] if c["n"]]
    L += ["", f"Cells with data: {len(done)} of {len(s['cells'])}. Cells with any unexpected outcome: "
          f"{sum(c['unexpected'] > 0 for c in done)}. Trials where reply and wire disagree: "
          f"{sum(c['disagree'] for c in done)}.", "",
          "## Pulses observed / valid trials (expected in brackets: act or no)", "",
          "| Test | " + " | ".join(f"{a} F{f}" for a in ARCHS for f in FRESH) + " |",
          "|---|" + "---|" * 12]
    index = {(c["test"], c["arch"], c["fresh"]): c for c in s["cells"]}
    for t in TESTS:
        row = []
        for a in ARCHS:
            for f in FRESH:
                c = index.get((t, a, f))
                row.append("-" if c is None or not c["n"] else
                           f"{c['acted']}/{c['n']} ({'act' if c['expected'] else 'no'})" + (" FAIL" if c["unexpected"] else ""))
        L.append(f"| {t} | " + " | ".join(row) + " |")
    L += ["", "## Rejection or acceptance reasons", "", "| Test | Arch | F | Reasons |", "|---|---|---|---|"]
    for c in done:
        L.append(f"| {c['test']} | {c['arch']} | {c['fresh']} | " +
                 ", ".join(f"{k} {v}" for k, v in c["reasons"].items()) + " |")
    L += ["", "## Reset race (architecture C)", "",
          "| F | n | commands with 0 pulses | 1 | 2 or more | allowed max | over allowed | first attempt acted | of which truncated |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in s["race"]:
        L.append(f"| {r['fresh']} | {r['n']} | {r['total_0']} | {r['total_1']} | {r['total_2plus']} | "
                 f"{r['max_allowed']} | {r['over_limit']} | {r['first_acted']} | {r['first_truncated']} |")
    z = s["fuzz"]
    L += ["", "## Single-character mutation test (C, F3)", "",
          f"{z['n']} mutated requests, {z['acted']} actuated. Reasons: " +
          ", ".join(f"{k} {v}" for k, v in z["reasons"].items()), "",
          "## Cost of accepted legitimate requests", "",
          "| Arch | F | n | authority time us median / p95 / max | NVS commit us median / max | round trip ms median / p95 | request bytes |",
          "|---|---|---|---|---|---|---|"]
    for r in s["latency"]:
        p, t, nv = r["proc_us"], r["rtt_ms"], r.get("nvs_us")
        L.append(f"| {r['arch']} | {r['fresh']} | {p['n']} | {p['median']:.0f} / {p['p95']:.0f} / {p['max']:.0f} | "
                 + (f"{nv['median']:.0f} / {nv['max']:.0f}" if nv else "-")
                 + f" | {t['median']:.1f} / {t['p95']:.1f} | {r['request_bytes']['median']:.0f} |")
    if "pulse_width_us" in s:
        w = s["pulse_width_us"]
        L += ["", f"Observed pulse widths in matrix trials: {w['n']} pulses, {w['min']} to {w['max']} us."]
    return "\n".join(L) + "\n"


def main() -> None:
    run = Path(sys.argv[1])
    s = summarise(run)
    (run / "results.json").write_text(json.dumps(s, indent=1), encoding="utf-8")
    (run / "results.md").write_text(markdown(s), encoding="utf-8")
    print(markdown(s))


if __name__ == "__main__":
    main()
