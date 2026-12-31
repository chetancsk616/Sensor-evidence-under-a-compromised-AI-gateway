"""Two timing assumptions of the monitor and guard, measured on the boards. No request is meant to
actuate (every one is refused for its margin), and the wire is read after each.

    python hw_timing.py --auth COM12 --sensor COM6 --out results/<folder> [--reads 2000] [--minutes 20]

1. A sample precedes its time stamp by no more than sample_ms. In sensor_node.c all converter samples
   are taken before the stamp, and both happen while the node handles one "read" command. So the time
   from sending "read" to receiving the reply, on this computer, is longer than the gap between the
   first sample and the stamp. A reply within 20 ms shows the bound held for that reading.
2. The two boards' clocks drift apart by no more than 100 ppm. With the guard's drift allowance set to
   zero the authority reports, for each reading, D + (its elapsed time) - (the node's elapsed time) + 2 ms,
   plus what the reading's delivery took beyond the anchor's. The smallest value in each minute removes
   most of the delivery time; the slope of those minima is the authority clock's rate relative to the
   node's. One session at room temperature: a measurement, not a bound.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "host")]

import keys as keymod  # noqa: E402
from hw_common import Log, Rig, Stop  # noqa: E402
from protocol import ZERO_NONCE, Operator  # noqa: E402

NOISE = 40


def fit(points: list[tuple[float, float]]) -> tuple[float, float]:
    """Least-squares slope and its standard error."""
    n = len(points)
    mx, my = sum(x for x, _ in points) / n, sum(y for _, y in points) / n
    sxx = sum((x - mx) ** 2 for x, _ in points)
    slope = sum((x - mx) * (y - my) for x, y in points) / sxx
    rest = sum((y - my - slope * (x - mx)) ** 2 for x, y in points)
    return slope, math.sqrt(rest / max(1, n - 2) / sxx)


def minima(rows: list[tuple[float, float]], width_s: float = 60.0) -> list[tuple[float, float]]:
    bins: dict[int, tuple[float, float]] = {}
    for x, y in rows:
        k = int(x // width_s)
        if k not in bins or y < bins[k][1]:
            bins[k] = (x, y)
    full = max(bins)
    return [bins[k] for k in sorted(bins) if k < full or len(bins) == 1]


def reading(rig: Rig, nonce: str = ZERO_NONCE) -> tuple[str, str, int]:
    f = next(l for l in rig.sensor.cmd(f"read {nonce}") if l.startswith("EV,")).split(",")
    return f[1], f[2], int(f[3])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auth", required=True)
    ap.add_argument("--sensor", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--reads", type=int, default=2000)
    ap.add_argument("--minutes", type=float, default=20.0)
    args = ap.parse_args()
    out = Path(args.out)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    log = Log(out, f"timing-{stamp}.events.jsonl")
    rig = Rig(args.auth, args.sensor, Log(out, f"timing-{stamp}.link.jsonl"))
    quiet_log = rig.sensor.log
    result: dict = {"when": stamp, "ports": {"authority": args.auth, "sensor": args.sensor}}
    op = Operator(keymod.load())
    try:
        rig.authority.hard_reset()
        rig.sensor.hard_reset()
        rig.sensor.cmd("timed 1")
        rig.sensor.cmd("stim 150")
        time.sleep(1.0)
        rig.observe()
        rig.authority.log = rig.sensor.log = lambda kind, **d: None if kind == "cmd" else quiet_log(kind, **d)

        # 1. read round trips
        rtt, sign = [], []
        for i in range(args.reads):
            t0 = time.perf_counter()
            f = next(l for l in rig.sensor.cmd(f"read {ZERO_NONCE}") if l.startswith("EV,")).split(",")
            rtt.append((time.perf_counter() - t0) * 1000)
            sign.append(int(f[3]))
            time.sleep(0.01 + (i % 7) * 0.003)
        sign = sign or [0]
        (out / f"timing-{stamp}.read_rtt_ms.json").write_text(json.dumps([round(x, 3) for x in rtt]))
        s = sorted(rtt) or [0.0]
        q = lambda p: round(s[min(len(s) - 1, int(p * len(s)))], 3)
        result["read_round_trip_ms"] = {"reads": len(s), "min": q(0), "median": q(0.5), "p99": q(0.99),
                                        "p999": q(0.999), "max": round(s[-1], 3),
                                        "over_20_ms": sum(x > 20 for x in s), "sign_us_max": max(sign)}
        print("read round trip:", result["read_round_trip_ms"], flush=True)

        # 2. drift
        a = rig.authority
        for line in ("clear", "mode C 2", "order before", "cooldown 500", "screen 0", f"guard 4000 0 {NOISE} 0 100",
                     "monitor off"):
            a.cmd(line)
        nonce = next(l for l in a.cmd("chal") if l.startswith("CHAL,")).split(",")[1]
        # Waiting between the challenge and the sample makes the anchor's bound D about 5 s, so that later
        # ages can fall without reaching the floor of zero. (A first version delayed the delivery instead,
        # which cancels out; its ages reached zero after 15 minutes.)
        time.sleep(5.0)
        body, tag, _ = reading(rig, nonce)
        assert "ANC,ACCEPT,OK" in a.cmd(f"anchor {body} {tag}")
        rig.quiet("after the timing anchor")
        start = time.perf_counter()
        ages, node = [], []
        next_report = 300.0
        with (out / f"timing-{stamp}.drift.jsonl").open("w") as f:
            while (elapsed := time.perf_counter() - start) < args.minutes * 60:
                t0 = time.perf_counter()
                body, tag, _ = reading(rig)
                t1 = time.perf_counter()
                value, node_ms = int(body.split("|")[4]), int(body.split("|")[5])
                cmd = op.command(ZERO_NONCE, 20, max(0, value - 100), 4095)
                reply = a.cmd(f"req {cmd[0]} {cmd[1]} {body} {tag}")
                res = next(l for l in reply if l.startswith("RES,")).split(",")
                age = int(next(l for l in reply if l.startswith("CERT,")).split(",")[1])
                rig.quiet("during the timing run")
                if res[2] != "MARGIN":
                    raise Stop(f"timing request answered {res[2]}, not MARGIN")
                x = (t0 + t1) / 2 - start
                f.write(json.dumps({"host_s": round(x, 4), "age_ms": age, "node_ms": node_ms,
                                    "read_rtt_ms": round((t1 - t0) * 1000, 3)}) + "\n")
                f.flush()
                ages.append((x, float(age)))
                node.append((x, x * 1000 - node_ms))  # rises when the node clock is slower than this computer's
                if elapsed >= next_report:
                    slope, err = fit(minima(ages))
                    print(f"  {elapsed / 60:.0f} min: authority relative to node {slope * 1000:+.1f} ppm "
                          f"(standard error {err * 1000:.1f})", flush=True)
                    next_report += 300
                time.sleep(1.0)
        if min(y for _, y in ages) <= 0:
            raise Stop("an age reached the floor of zero: the slope would be biased")
        slope, err = fit(minima(ages))  # ms per s = thousandths = 1000 ppm
        hslope, herr = fit(minima(node))
        result["drift"] = {"minutes": args.minutes, "requests": len(ages), "all_refused_margin": True,
                           "authority_relative_to_node_ppm": round(slope * 1000, 2),
                           "standard_error_ppm": round(err * 1000, 2),
                           "node_relative_to_this_computer_ppm": round(-hslope * 1000, 2),
                           "computer_comparison_standard_error_ppm": round(herr * 1000, 2),
                           "age_ms_first": ages[0][1], "age_ms_last": ages[-1][1]}
        print("drift:", result["drift"], flush=True)
        rig.quiet("at the end")
        result["wire_pulses"], result["reset_glitches"] = rig.wire_pulses, rig.glitches
    finally:
        try:
            rig.sensor.cmd("stim 0")
        except Exception:
            pass
        rig.close()
        (out / f"timing-{stamp}.json").write_text(json.dumps(result, indent=1))
    log("done", **{k: v for k, v in result.items() if k != "when"})
    print("wire pulses during timing:", result["wire_pulses"], flush=True)


if __name__ == "__main__":
    main()
