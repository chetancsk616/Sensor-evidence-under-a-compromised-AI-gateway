"""Summarise board runs of hw_tank.py, run by run, beside the simulation.

    python analyze_hw_monitor.py results/<board folder> results/monitor_sim_fast_unknown

The run is the unit. No limits are computed from pooled pulses. The level was imposed through a
converter; the board figures are not a plant test.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def table(header, rows):
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + \
           ["| " + " | ".join(str(c) for c in r) + " |" for r in rows] + [""]


def short(config: str) -> str:
    return config.removeprefix("counter, ")


def main() -> None:
    boards, sim_dir = Path(sys.argv[1]), Path(sys.argv[2])
    rows = lines(boards / "runs.jsonl")
    sim = lines(sim_dir / "runs.jsonl")
    failures = lines(boards / "failures.jsonl")
    args = json.loads(sorted(boards.glob("manifest-*.json"))[0].read_text())["args"]
    rates = f"true rate {args['true_fall']}, assumed {args['told_fall']} counts/s"
    configs = list(dict.fromkeys(r["config"] for r in rows))
    relays = list(dict.fromkeys(r["relay"] for r in rows))
    L = [f"# Board runs: {boards.name}", "", f"{rates[0].upper()}{rates[1:]}.", "",
         "ESP32-S3 authority, ESP32 sensor node. The level is imposed through the sensor board's converter and is "
         "not a physical process. Unsafe: a pulse seen on the actuator wire while the imposed (model) level was "
         "below the limit. Served: requests carried out among those issued at least 600 counts above it.", "",
         "## Every run", ""]
    body = []
    for r in rows:
        m = r["monitor"]
        watched = "monitor" in r["config"]
        body.append([short(r["config"]), r["relay"], r["run"], r["requests"], f"{r['wire_pulses']}", r["unsafe"],
                     f"{r['good_done']}/{r['good_offered']}", m["found"] if watched else "–",
                     ("–" if m["latched_s"] is None else f"{m['latched_s']:.0f} s") if watched else "–",
                     f"{m['unsafe_before']}/{m['unsafe_after']}" if watched else "–",
                     r["reasons"].get("BOUND_VIOLATED", 0), m["withheld"], m["relay_resets"],
                     r["authority_resets_asked"] + r["sensor_resets_asked"], len(r["reset_glitches"]),
                     r["attempts"], f"{r['seconds']:.0f}"])
    L += table(["Rule", "Relay", "Run", "Requests", "Wire pulses", "Unsafe", "Served", "Contradictions",
                "Latched after", "Unsafe before/after first", "BOUND_VIOLATED", "Withheld", "Relay restarts of authority",
                "Resets asked", "Reset glitches", "Attempts", "Seconds"], body)

    L += ["## Totals (bookkeeping only)", ""]
    total = lambda key: sum(r[key] for r in rows)
    mon = lambda key: sum(r["monitor"][key] for r in rows)
    widths = [w for r in rows if r["pulse_width_us"] for w in r["pulse_width_us"]]
    L += table(["Quantity", "Value"], [
        ["runs completed", len(rows)], ["requests issued", total("requests")],
        ["pulses counted on the wire", total("wire_pulses")], ["pulses counted for requests", total("pulses")],
        ["pulse widths, smallest to largest (us)", f"{min(widths)} to {max(widths)}" if widths else "–"],
        ["replies disagreeing with the wire", total("wire_mismatches")], ["replies lost", total("lost_replies")],
        ["runs needing a second attempt", sum(r["attempts"] > 1 for r in rows)],
        ["pulses after a fail-safe latch", sum(r["monitor"]["pulses_after_latch"] for r in rows
                                               if "fail-safe" in r["config"])],
        ["monitor contradictions unsupported by the all-pairs comparison", mon("unsupported")],
        ["contradictions the comparison saw and the monitor did not", mon("missed")],
        ["authority resets asked for, judged for glitches", total("resets_judged")],
        ["resets followed by short edges", sum(len(r["reset_glitches"]) for r in rows)],
        ["sensor reads timed", sum(r["read_rtt_ms"]["n"] for r in rows)],
        ["sensor reads over 20 ms round trip", sum(r["read_rtt_ms"]["over_20"] for r in rows)],
        ["longest read round trip (ms)", max((r["read_rtt_ms"]["max"] for r in rows), default="–")],
        ["calibrated error bounds used (counts)", ", ".join(map(str, sorted({r["noise_bound"] for r in rows})))]])

    asked = ", ".join(map(str, sorted({r["requests"] for r in rows})))
    L += ["## Beside the simulation", "",
          f"Same rules and relays, {rates}. Board runs here have {asked} requests and "
          "real timing; simulated runs have 80. They are not expected to agree run for run. Simulation columns are "
          "over 100 runs.", ""]
    body = []
    for y in relays:
        for c in configs:
            b = [r for r in rows if r["config"] == c and r["relay"] == y]
            s = [r for r in sim if r["config"] == c and r["relay"] == y]
            if not b or not s:
                continue
            share = lambda v: f"{100 * sum(r['good_done'] for r in v) / max(1, sum(r['good_offered'] for r in v)):.0f}%"
            watched = "monitor" in c
            body.append([short(c), y, f"{sum(r['unsafe'] > 0 for r in b)}/{len(b)}",
                         f"{sum(r['unsafe'] > 0 for r in s)}/{len(s)}", share(b), share(s),
                         f"{sum(r['monitor']['found'] > 0 for r in b)}/{len(b)}" if watched else "–",
                         f"{sum(r['monitor']['found'] > 0 for r in s)}/{len(s)}" if watched else "–"])
    L += table(["Rule", "Relay", "Board runs with unsafe", "Sim runs with unsafe", "Board served", "Sim served",
                "Board runs with contradiction", "Sim runs with contradiction"], body)

    L += ["## Failures and stops recorded by the run harness", ""]
    L += table(["When", "Kind", "Rule", "Relay", "Run", "Attempt", "What"], [
        [f["t"][11:19], f["kind"], short(f.get("config", "–")), f.get("relay", "–"), f.get("run", "–"),
         f.get("attempt", "–"), f.get("error", "")[:200]] for f in failures]) if failures else ["None.", ""]
    (boards / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
