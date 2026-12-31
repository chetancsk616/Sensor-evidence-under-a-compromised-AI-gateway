"""Summarise the rate-monitor runs of SPEC.md amendment 4 and check what was expected beforehand.

    python analyze_monitor.py results          reads results/monitor_*, writes results/monitor_summary.md

Simulation only: the level is imposed by tank.py on the compiled authority on a virtual clock.
"""
from __future__ import annotations

import json
import statistics
import sys
from collections import Counter
from pathlib import Path

SETTINGS = (("monitor_sim", 100, 100, "age_sim"), ("monitor_sim_200", 200, 200, "age_sim_200"),
            ("monitor_sim_50", 50, 50, "age_sim_50"),
            ("monitor_sim_fast_unknown", 200, 100, "age_sim_fast_unknown"))
BASE = "counter, certified age"
SHORT = "counter, maximum age 0.5 s"
FS, AD, SHORT_FS = BASE + ", fail-safe monitor", BASE + ", adaptive monitor", SHORT + ", fail-safe monitor"
CONFIG_ORDER = (BASE, FS, AD, SHORT, SHORT_FS, "counter, maximum age 2 s", "counter, maximum age 5 s",
                "counter, maximum age 10 s")
PAIRS = ((BASE, FS), (BASE, AD), (SHORT, SHORT_FS))  # unmonitored, monitored
RELAYS = ("honest", "slow", "hostile", "hostile from start", "evasive", "evasive with resets")
OUTCOME = ("requests", "pulses", "unsafe", "worst_deficit", "good_offered", "good_done", "challenges", "reasons")


def load(path: Path) -> dict[tuple[str, str, int], dict]:
    rows = [json.loads(x) for x in (path / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
    return {(r["config"], r["relay"], r["run"]): r for r in rows}


def same(a: dict, b: dict) -> bool:
    return all(a[k] == b[k] for k in OUTCOME)


def table(header, rows):
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + \
           ["| " + " | ".join(str(c) for c in r) + " |" for r in rows] + [""]


def percent(a: float, b: float) -> str:
    return f"{100 * a / b:.1f}%" if b else "–"


def cell(rows: list[dict]) -> dict:
    t = Counter()
    for r in rows:
        for k in ("requests", "pulses", "unsafe", "good_offered", "good_done"):
            t[k] += r[k]
        t["refused"] += r["reasons"].get("BOUND_VIOLATED", 0)
        t["unsafe_runs"] += r["unsafe"] > 0
        m = r["monitor"]
        for k in ("found", "unsupported", "oracle", "missed", "unsafe_before", "unsafe_after",
                  "pulses_after_latch", "withheld", "relay_resets"):
            t[k] += m[k]
        t["detected_runs"] += m["first_found_s"] is not None
        t["latched_runs"] += m["latched_s"] is not None
        t["onset_runs"] += m["onset_s"] is not None
    out = dict(t, runs=len(rows))
    out["delays"] = sorted(r["monitor"]["first_found_s"] - r["monitor"]["onset_s"] for r in rows
                           if r["monitor"]["first_found_s"] is not None and r["monitor"]["onset_s"] is not None)
    out["rate_in_use"] = max(r["monitor"]["rate_in_use"] for r in rows)
    return out


def quantiles(v: list[float]) -> str:
    if not v:
        return "–"
    return f"{statistics.median(v):.1f} / {v[min(len(v) - 1, int(0.9 * len(v)))]:.1f} / {v[-1]:.1f}"


def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "results")
    L = ["# Rate monitor (SPEC.md amendment 4): simulation results", "",
         "Simulated runs only. The level is imposed by `tank.py` on the compiled authority and sensor code on a "
         "virtual clock; this is not a tank and not a hardware measurement. Unsafe: pump started while the imposed "
         "level was below the limit. Served: requests carried out among those issued while the level was at least "
         "600 above the limit (a withheld request counts as not served). Within a configuration pair and relay, "
         "run k has the same plant, jitter and relay seeds.", ""]
    checks: list[tuple[str, bool, str]] = []
    note = Counter()
    for name, true, told, earlier in SETTINGS:
        path = root / name
        if not (path / "runs.jsonl").exists():
            print(f"missing {path}")
            continue
        rows = load(path)
        runs = sorted({k for _, _, k in rows})
        cells = {(c, y): cell([rows[c, y, k] for k in runs]) for c in CONFIG_ORDER for y in RELAYS
                 if (c, y, runs[0]) in rows}
        monitored = [(c, y) for c, y in cells if "monitor" in c]
        note["runs"] += len(rows)
        for key in ("found", "unsupported", "oracle", "missed", "pulses_after_latch"):
            note[key] += sum(cells[m][key] for m in monitored)
        label = f"true rate {true}, assumed {told} counts/s"

        if true <= told:
            n = sum(r["monitor"]["found"] for r in rows.values())
            checks.append((f"(a) no contradiction, {label}", n == 0, f"{n} contradictions"))
            diff = sum(not same(rows[a, y, k], rows[b, y, k]) for a, b in PAIRS for y in RELAYS for k in runs)
            checks.append((f"(a) monitored = unmonitored decisions, {label}", diff == 0, f"{diff} runs differ"))
        else:
            early = sum(1 for r in rows.values() if r["monitor"]["first_found_s"] is not None and
                        (r["monitor"]["onset_s"] is None or
                         r["monitor"]["first_found_s"] < r["monitor"]["onset_s"]))
            checks.append((f"no contradiction before the first too-fast segment, {label}", early == 0,
                           f"{early} runs"))
        after = sum(r["monitor"]["pulses_after_latch"] for (c, _, _), r in rows.items() if "fail-safe" in c)
        checks.append((f"(b) no pump start after a latch, {label}", after == 0, f"{after} starts"))
        found = sum(rows[c, "evasive", k]["monitor"]["found"] for c, y in monitored if y == "evasive" for k in runs)
        diff = sum(not same(rows[a, "evasive", k], rows[b, "evasive", k]) for a, b in PAIRS for k in runs)
        checks.append((f"(d) evasive relay: nothing found and monitored = unmonitored, {label}",
                       found == 0 and diff == 0, f"{found} contradictions, {diff} runs differ"))
        top = max(r["monitor"]["rate_in_use"] for (c, _, _), r in rows.items() if c == AD)
        checks.append((f"(f) adaptive bound at most the true or assumed rate, {label}", top <= max(true, told),
                       f"largest {top}"))
        old = root / earlier
        if (old / "runs.jsonl").exists():
            before = load(old)
            keys = [k for k in before if k in rows]
            diff = sum(not same(before[k], rows[k]) for k in keys)
            checks.append((f"(g) earlier runs reproduced, {label}", bool(keys) and diff == 0,
                           f"{len(keys)} runs compared, {diff} differ"))

        L += [f"## {label.capitalize()} ({len(runs)} runs per cell)", ""]
        for y in RELAYS:
            body = []
            for c in CONFIG_ORDER:
                v = cells.get((c, y))
                if not v:
                    continue
                watched = "monitor" in c
                body.append([c, f"{v['unsafe']}/{v['pulses']}", f"{v['unsafe_runs']}/{v['runs']}",
                             f"{v['good_done']}/{v['good_offered']} ({percent(v['good_done'], v['good_offered'])})",
                             f"{v['detected_runs']}" if watched else "–",
                             quantiles(v["delays"]) if watched and true > told else "–",
                             f"{v['unsafe_before']} / {v['unsafe_after']}" if watched else "–",
                             v["refused"] if watched else "–", v["withheld"], v["relay_resets"]])
            L += [f"### Relay: {y}", ""] + table(
                ["Configuration", "Unsafe starts", "Runs with one", "Served", "Runs with a contradiction",
                 "Delay s: median / 90% / max", "Unsafe before / after it", "BOUND_VIOLATED", "Withheld",
                 "Relay restarts"], body)
        body = []
        for a, b in PAIRS:
            for y in RELAYS:
                du = [rows[b, y, k]["unsafe"] - rows[a, y, k]["unsafe"] for k in runs]
                ds = [rows[b, y, k]["good_done"] - rows[a, y, k]["good_done"] for k in runs]
                body.append([f"{b} − {a.removeprefix('counter, ')}", y, sum(du),
                             f"{sum(d < 0 for d in du)} / {sum(d == 0 for d in du)} / {sum(d > 0 for d in du)}",
                             f"{sum(ds) / len(ds):+.2f}"])
        L += ["### Paired differences, run by run (monitored minus unmonitored)", ""] + table(
            ["Pair", "Relay", "Unsafe starts, total", "Runs fewer / equal / more unsafe",
             "Good requests served per run"], body)
        if true > told:
            body = [[c, y, cells[c, y]["onset_runs"], cells[c, y]["detected_runs"], cells[c, y]["latched_runs"],
                     cells[c, y]["rate_in_use"]] for c in (FS, AD, SHORT_FS) for y in RELAYS if (c, y) in cells]
            L += ["### Detection", ""] + table(["Configuration", "Relay", "Runs with a too-fast segment",
                                                "Runs with a contradiction", "Runs latched",
                                                "Largest rate in use"], body)

    checks.append(("monitor contradictions unsupported by the all-pairs comparison", note["unsupported"] == 0,
                   f"{note['unsupported']} of {note['found']}"))
    L += ["## Expected beforehand, checked", ""] + table(
        ["Check", "Held", "Detail"], [[c, "yes" if ok else "**NO**", d] for c, ok, d in checks])
    L += [f"Runs: {note['runs']}. In monitored configurations the all-pairs comparison saw a contradiction on "
          f"{note['oracle']} deliveries; the monitor, with its bounded history, reported none on {note['missed']} "
          f"of them. Pump starts after a latch: {note['pulses_after_latch']}.", "",
          "Expectations (c) and (e) concern sizes; read them from the tables.", ""]
    (root / "monitor_summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    for c, ok, d in checks:
        print("held " if ok else "NOT  ", c, "-", d)
    print(f"runs {note['runs']}, oracle {note['oracle']}, missed {note['missed']}, found {note['found']}")


if __name__ == "__main__":
    main()
