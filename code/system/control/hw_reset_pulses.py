"""Does resetting the authority put edges on the actuator wire? No request to actuate is sent.

    python hw_reset_pulses.py --auth COM12 --sensor COM6 --out results/<folder> [--repeats 20]

For each way of resetting: read and clear the sensor board's pulse count, reset the authority, wait,
read the count again. Also a control with no reset.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "host")]

from hw_common import Log, Rig  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auth", required=True)
    ap.add_argument("--sensor", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--repeats", type=int, default=20)
    ap.add_argument("--kinds", default="no reset,software restart,reset line")
    ap.add_argument("--stim", type=int, default=0, help="converter step of the sensor board during the trials")
    args = ap.parse_args()
    out = Path(args.out)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    log = Log(out, f"reset-pulses-{stamp}.events.jsonl")
    rig = Rig(args.auth, args.sensor, log)
    rig.authority.on_reset = lambda: None  # count every edge here: nothing is set aside as a reset glitch
    rows = []
    try:
        rig.sensor.cmd(f"stim {args.stim}")
        time.sleep(0.5)
        for kind in args.kinds.split(","):
            for i in range(args.repeats):
                time.sleep(0.5)
                before = rig.observe()
                if kind == "software restart":
                    rig.authority.restart()
                elif kind == "reset line":
                    rig.authority.hard_reset()
                time.sleep(1.0)
                count, widths, level = rig.observe()
                rows.append({"kind": kind, "trial": i, "pulses_before": before[0], "pulses": count,
                             "widths_us": widths, "level_after": level, "stim": args.stim})
            got = [r for r in rows if r["kind"] == kind]
            print(f"{kind}: {sum(r['pulses'] > 0 for r in got)} of {len(got)} trials with edges; widths us "
                  f"{sorted(w for r in got for w in r['widths_us'])}; wire high afterwards in "
                  f"{sum(r['level_after'] for r in got)}", flush=True)
    finally:
        rig.close()
        (out / f"reset-pulses-{stamp}.json").write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main()
