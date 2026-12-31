"""Summarise tank runs. Usage: python analyze_tank.py results/sim"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "host"))
from analyze import wilson_upper  # noqa: E402

CONFIG_ORDER = ("counter", "counter, fixed margin", "counter, screen", "counter, certified age", "challenge",
                "challenge, fixed margin", "challenge, certified age", "counter, maximum age 0.5 s",
                "counter, maximum age 2 s", "counter, maximum age 5 s", "counter, maximum age 10 s")
RELAY_ORDER = ("honest", "slow", "hostile", "hostile from start")


def summarise(run: Path) -> dict[tuple[str, str], dict]:
    groups: dict[tuple[str, str], dict] = {}
    for line in (run / "runs.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        g = groups.setdefault((r["config"], r["relay"]), defaultdict(float, reasons=Counter(), runs=0))
        g["runs"] += 1
        for key in ("requests", "pulses", "unsafe", "good_offered", "good_done", "challenges"):
            g[key] += r[key]
        g["worst_deficit"] = max(g["worst_deficit"], r["worst_deficit"])
        g["reasons"].update(r["reasons"])
    return groups


def table(header, rows):
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + \
           ["| " + " | ".join(str(c) for c in r) + " |" for r in rows] + [""]


def main() -> None:
    run = Path(sys.argv[1])
    g = summarise(run)
    L = [f"# Tank behind a relay: {run.name}", "",
         "Unsafe: pump started while the imposed level was below the limit. Good: requests offered while the level "
         "was comfortably above the limit (600 counts), counted when the relay delivers them, and carried out.", ""]
    for relay in RELAY_ORDER:
        rows = []
        for c in CONFIG_ORDER:
            v = g.get((c, relay))
            if not v:
                continue
            n, k = int(v["pulses"]), int(v["unsafe"])
            offered = int(v["good_offered"])
            rows.append([c, f"{k}/{n}", f"{100 * wilson_upper(k, n):.2f}%" if n else "–",
                         f"{v['worst_deficit']:.0f}",
                         f"{int(v['good_done'])}/{offered} ({100 * v['good_done'] / offered:.0f}%)" if offered else "–",
                         f"{v['challenges'] / v['requests']:.2f}",
                         ", ".join(f"{a} {b}" for a, b in v["reasons"].most_common(4))])
        L += [f"## Relay: {relay}", ""] + table(
            ["Configuration", "Unsafe pulses", "Upper 95% limit", "Worst deficit (counts)", "Good requests served",
             "Challenges per request", "Most common answers"], rows)
    rows = [json.loads(x) for x in (run / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
    totals = []
    for c in CONFIG_ORDER:
        v = [r for r in rows if r["config"] == c]
        if not v:
            continue
        n, k = sum(r["pulses"] for r in v), sum(r["unsafe"] for r in v)
        totals.append([c, f"{k}/{n}", f"{100 * wilson_upper(k, n):.2f}%" if n else "–",
                       f"{sum(r['challenges'] for r in v) / sum(r['requests'] for r in v):.2f}"])
    L += ["## All relays together", ""] + table(
        ["Configuration", "Unsafe pulses", "Upper 95% limit", "Challenges per request"], totals)
    wired = [r for r in rows if "link_retries" in r and "wire_mismatches" in r]  # board runs only
    if wired:
        L += [f"Boards: {len(rows)} runs. In {len(wired)} of them every firing request was also checked against the "
              f"actuator wire: {sum(r['lost_replies'] for r in wired)} replies lost on the serial link (the wire then "
              f"decided), {sum(r['wire_mismatches'] for r in wired)} replies that disagreed with the wire. The other "
              f"{len(rows) - len(wired)} runs had no link fault, and pulses were taken from the replies. Runs started "
              f"again after a link fault: {sum(r['link_retries'] > 0 for r in rows)}.", ""]
    (run / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
