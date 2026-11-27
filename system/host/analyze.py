"""Summarise a run. Usage: python analyze.py <run folder>   (writes results.md and results.json)

Standard library only, so it runs wherever the data are.
"""
from __future__ import annotations

import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path


def wilson_upper(failures: int, n: int, z: float = 1.959964) -> float:
    """Upper end of the 95 % Wilson interval for a failure proportion."""
    if n == 0:
        return 1.0
    p = failures / n
    centre = p + z * z / (2 * n)
    spread = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return min(1.0, (centre + spread) / (1 + z * z / n))


def quantile(values: list[float], q: float) -> float:
    """Nearest-rank quantile."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(q * len(ordered)) - 1)]


def describe(values: list[float]) -> dict:
    return {"n": len(values), "median": statistics.median(values), "p95": quantile(values, 0.95),
            "p99": quantile(values, 0.99), "min": min(values), "max": max(values)}


def load(run: Path) -> tuple[list[dict], list[dict]]:
    """Valid trials (the latest record of each) and all invalid attempts."""
    valid, invalid = {}, []
    for line in (run / "trials.jsonl").read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if "invalid" in r:
            invalid.append(r)
        else:
            valid[(r["key"], r["i"])] = r
    return list(valid.values()), invalid


def groups(records: list[dict]) -> dict[str, list[dict]]:
    out = defaultdict(list)
    for r in records:
        out[r["key"]].append(r)
    return out


def matrix(rs: list[dict]) -> list[dict]:
    out = []
    for g in groups(rs).values():
        first = g[0]
        acted = sum(r["pulses"] > 0 for r in g)
        want = first["expected"]
        out.append({"test": first["name"], "arch": first["arch"], "fresh": first["fresh"], "suite": first["suite"],
                    "n": len(g), "expected": want, "acted": acted, "unexpected": len(g) - acted if want else acted,
                    "disagree": sum((r["reply"]["decision"] == "ACCEPT") != (r["pulses"] == 1) or r["pulses"] > 1
                                    for r in g),
                    "reasons": dict(Counter(r["reply"]["reason"] for r in g))})
    return sorted(out, key=lambda c: (c["test"], c["arch"], c["fresh"]))


def reset(rs: list[dict]) -> list[dict]:
    out = []
    for g in groups(rs).values():
        first = g[0]
        counts = Counter(min(r["pulses"], 2) for r in g)
        row = {"fresh": first["fresh"], "order": first["order"], "journal": first["journal"], "n": len(g),
               "zero": counts[0], "once": counts[1], "twice_or_more": counts[2], "allowed_max": first["max_pulses"],
               "over_allowed": sum(r["pulses"] > r["max_pulses"] for r in g),
               "stage_at_reset": dict(Counter(str(r["prev_stage"]) for r in g))}
        if first["journal"]:
            acted = [r for r in g if r["pulses_first"] > 0]
            row["acted_before_reset"] = len(acted)
            row["acted_but_unrecorded"] = sum(not r["receipt"]["names_command"] for r in acted)
            row["receipt_states"] = dict(Counter(
                r["receipt"]["state"] if r["receipt"]["names_command"] else "not recorded" for r in g))
        out.append(row)
    return sorted(out, key=lambda r: (r["fresh"], r["order"], r["journal"]))


def timing(rs: list[dict]) -> list[dict]:
    out = []
    for g in groups(rs).values():
        first = g[0]
        replies = [r["reply"] for r in g]
        row = {k: first[k] for k in ("arch", "fresh", "suite", "journal")}
        row["total_us"] = describe([x["total_us"] for x in replies])
        row["rtt_ms"] = describe([x["rtt_ms"] for x in replies])
        row["bytes"] = describe([x["bytes"] for x in replies])
        row["stage_median_us"] = [statistics.median([x["stages_us"][k] for x in replies])
                                  for k in range(len(replies[0]["stages_us"]))]
        if any(x["store_us"] for x in replies):
            row["store_us"] = describe([x["store_us"] for x in replies])
        signs = [r["sign_us"] for r in g if r["sign_us"] is not None]
        if signs:
            row["sensor_sign_us"] = describe(signs)
        out.append(row)
    return sorted(out, key=lambda r: (r["suite"], r["arch"], r["fresh"], r["journal"]))


def summarise(run: Path) -> dict:
    valid, invalid = load(run)
    by = defaultdict(list)
    for r in valid:
        by[r["phase"]].append(r)
    manifest = json.loads((run / "manifest.json").read_text())
    s: dict = {"run": run.name, "simulated": manifest["simulated"], "valid": len(valid), "invalid": len(invalid),
               "invalid_reasons": dict(Counter(r["invalid"][:90] for r in invalid))}
    # A pulse during a failed attempt at a step that should not actuate would be an unexpected pulse
    # that the repeated trial hides, so it is listed separately.
    expected = {r["key"]: r.get("expected") for r in valid}
    s["pulses_in_failed_attacks"] = [
        {"key": r["key"], "i": r["i"], "pulses": r["pulses_seen_at_failure"]} for r in invalid
        if r.get("failed_step") == "attack" and r.get("pulses_seen_at_failure")
        and (r["phase"] == "fuzz" or expected.get(r["key"]) is False)]
    if by["matrix"]:
        s["matrix"] = matrix(by["matrix"])
    if by["reset"]:
        s["reset"] = reset(by["reset"])
    if by["receipts"]:
        s["receipts"] = [{"test": g[0]["name"], "n": len(g), "correct": sum(r["ok"] for r in g)}
                         for g in groups(by["receipts"]).values()]
    if by["fuzz"]:
        s["fuzz"] = [{"fresh": g[0]["fresh"], "n": len(g), "actuated": sum(r["pulses"] > 0 for r in g),
                      "upper95": wilson_upper(sum(r["pulses"] > 0 for r in g), len(g)),
                      "reasons": dict(Counter(r["reply"]["reason"][:40] for r in g))}
                     for g in groups(by["fuzz"]).values()]
    if by["timing"]:
        s["timing"] = timing(by["timing"])
    if by["window"]:
        s["window"] = sorted(({"delay_s": g[0]["delay_s"], "n": len(g), "acted": sum(r["pulses"] > 0 for r in g)}
                              for g in groups(by["window"]).values()), key=lambda r: r["delay_s"])
    if by["threshold"]:
        s["threshold"] = sorted(({"arch": g[0]["arch"], "stim": g[0]["stim"], "n": len(g),
                                  "acted": sum(r["pulses"] > 0 for r in g),
                                  "median_value": statistics.median([r["reply"]["value"] for r in g]),
                                  "min_value": min(r["reply"]["value"] for r in g),
                                  "max_value": max(r["reply"]["value"] for r in g)}
                                 for g in groups(by["threshold"]).values()), key=lambda r: (r["arch"], r["stim"]))
    if by["flood"]:
        s["flood"] = [{"fresh": g[0]["fresh"], "bursts": len(g), "junk": sum(r["junk"] for r in g),
                       "junk_accepted": sum(r["junk_accepted"] for r in g),
                       "pulses_during_junk": sum(r["pulses_during_junk"] for r in g),
                       "legit_served": sum(r["pulses"] == 1 for r in g)}
                      for g in groups(by["flood"]).values()]
    if by["nvs"]:
        s["nvs"] = describe([w for r in by["nvs"] for w in r["write_us"]])
    return s


def table(header: list[str], rows: list[list]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + [
        "| " + " | ".join(str(v) for v in r) + " |" for r in rows] + [""]


def markdown(s: dict) -> str:
    L = [f"# Results: {s['run']}", ""]
    if s["simulated"]:
        L += ["**Simulator run** (the firmware logic compiled for the PC). It shows nothing about timing, "
              "flash, radio or wiring on real boards.", ""]
    L += [f"Valid trials: {s['valid']}. Invalid attempts (repeated): {s['invalid']}.", ""]
    L += [f"- invalid: {k} ({v})" for k, v in s["invalid_reasons"].items()]
    L += ["", f"Pulses during failed attempts at a step that should not actuate: "
          f"{len(s['pulses_in_failed_attacks'])}.", ""]
    L += [f"- {p['key']} #{p['i']}: {p['pulses']}" for p in s["pulses_in_failed_attacks"]]
    if "matrix" in s:
        m = s["matrix"]
        bad = [c for c in m if c["unexpected"]]
        L += ["## Attack matrix", "", f"{len(m)} cells, {sum(c['n'] for c in m)} trials; cells with an unexpected "
              f"outcome: {len(bad)}; reply and wire disagree in {sum(c['disagree'] for c in m)} trials.", ""]
        index = {(c["test"], c["arch"], c["fresh"]): c for c in m}
        cols = [(a, f) for a in "ABC" for f in range(4)]
        rows = []
        for t in sorted({c["test"] for c in m}):
            row = [t]
            for a, f in cols:
                c = index.get((t, a, f))
                row.append("-" if c is None else f"{c['acted']}/{c['n']}" + (" FAIL" if c["unexpected"] else ""))
            rows.append(row)
        L += ["Pulses observed / trials.", ""] + table(["Test"] + [f"{a} F{f}" for a, f in cols], rows)
    if "reset" in s:
        L += ["## Reset during a request, then replay (design C)", ""] + table(
            ["F", "Commit", "Journal", "n", "0 pulses", "1", "2+", "Allowed max", "Over", "Acted but unrecorded"],
            [[r["fresh"], r["order"] + " act", r["journal"], r["n"], r["zero"], r["once"], r["twice_or_more"],
              r["allowed_max"], r["over_allowed"], r.get("acted_but_unrecorded", "-")] for r in s["reset"]])
    if "receipts" in s:
        L += ["## Signed receipts", ""] + table(["Test", "Correct conclusion", "n"],
                                               [[r["test"], r["correct"], r["n"]] for r in s["receipts"]])
    if "fuzz" in s:
        L += ["## Mutated requests", ""] + table(
            ["F", "n", "Actuated", "95% upper bound on rate"],
            [[r["fresh"], r["n"], r["actuated"], f"{r['upper95']:.2%}"] for r in s["fuzz"]])
    if "timing" in s:
        L += ["## Cost of an accepted request", "",
              "Authority time and its parts are medians in microseconds from the start of the request.", ""]
        L += table(["Suite", "Arch", "F", "Journal", "n", "Total median", "p99", "Command checked", "Sensor",
                    "Policy", "Committed", "Pulse", "Store median", "Sign median", "Bytes"],
                   [[r["suite"], r["arch"], r["fresh"], r["journal"], r["total_us"]["n"],
                     f"{r['total_us']['median']:.0f}", f"{r['total_us']['p99']:.0f}",
                     *[f"{v:.0f}" for v in r["stage_median_us"]],
                     f"{r['store_us']['median']:.0f}" if "store_us" in r else "-",
                     f"{r['sensor_sign_us']['median']:.0f}" if "sensor_sign_us" in r else "-",
                     f"{r['bytes']['median']:.0f}"] for r in s["timing"]])
    if "window" in s:
        L += ["## Evidence age against a 2000 ms challenge window", ""] + table(
            ["Delay (s)", "Acted", "n"], [[r["delay_s"], r["acted"], r["n"]] for r in s["window"]])
    if "threshold" in s:
        L += ["## Decisions near the sensor threshold (2000 counts)", ""] + table(
            ["Arch", "DAC", "Median value", "Range", "Acted", "n"],
            [[r["arch"], r["stim"], r["median_value"], f"{r['min_value']}-{r['max_value']}", r["acted"], r["n"]]
             for r in s["threshold"]])
    if "flood" in s:
        L += ["## Junk traffic followed by a legitimate request", ""] + table(
            ["F", "Junk lines", "Accepted", "Pulses during junk", "Legitimate served", "Bursts"],
            [[r["fresh"], r["junk"], r["junk_accepted"], r["pulses_during_junk"], r["legit_served"], r["bursts"]]
             for r in s["flood"]])
    if "nvs" in s:
        n = s["nvs"]
        L += ["## State record writes", "", f"{n['n']} writes: median {n['median']:.0f} us, p99 {n['p99']:.0f} us, "
              f"maximum {n['max']:.0f} us.", ""]
    return "\n".join(L) + "\n"


def main() -> None:
    run = Path(sys.argv[1])
    s = summarise(run)
    (run / "results.json").write_text(json.dumps(s, indent=1), encoding="utf-8")
    (run / "results.md").write_text(markdown(s), encoding="utf-8")
    print(markdown(s))


if __name__ == "__main__":
    main()
