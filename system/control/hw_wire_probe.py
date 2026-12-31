"""Which wires are connected? For the reset test with one wire removed.

    python hw_wire_probe.py --auth COM12 --sensor COM6 --out results/<folder>

1. Does the authority's converter input follow the sensor's converter (sensor GPIO25 -> authority
   input)? Read with requests that cannot actuate: their pulse is longer than the device allows.
2. Does the actuator wire work? One request that is accepted: exactly one 20 ms pulse must be seen.
No reset is made.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "host")]

import keys as keymod  # noqa: E402
from hw_common import Log, Rig  # noqa: E402
from protocol import ZERO_NONCE, Operator  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auth", required=True)
    ap.add_argument("--sensor", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    log = Log(out, f"probe-{stamp}.events.jsonl")
    rig = Rig(args.auth, args.sensor, log)
    op = Operator(keymod.load())
    result = {"when": stamp}

    def request(pulse_ms: int) -> tuple[list[str], int, list[int], int]:
        time.sleep(0.6)
        cmd = op.command(ZERO_NONCE, pulse_ms, 0, 4095)
        rig.quiet("before a probe request")
        reply = rig.authority.cmd(f"req {cmd[0]} {cmd[1]}")
        time.sleep(0.3)
        count, widths, level = rig.observe()
        return next(l for l in reply if l.startswith("RES,")).split(","), count, widths, level

    try:
        result["authority"] = [l for l in rig.authority.cmd("sys") if "mac" in l]
        result["sensor"] = [l for l in rig.sensor.cmd("sys") if "mac" in l]
        for line in ("clear", "mode B 2", "order before", "cooldown 500", "screen 0", "guard off", "monitor off"):
            rig.authority.cmd(line)
        rig.quiet("at the start")
        seen = {}
        for step in (0, 200, 0, 200):
            rig.sensor.cmd(f"stim {step}")
            time.sleep(0.2)
            res, count, _, level = request(201)  # longer than the 200 ms the device allows
            assert res[1] == "REJECT" and res[2] == "OVER_LIMIT" and not count and not level, (res, count, level)
            seen.setdefault(step, []).append(int(res[4]))
        result["authority_input_by_converter_step"] = seen
        rig.sensor.cmd("stim 0")
        res, count, widths, level = request(20)
        rig.judge(res[1] == "ACCEPT", count, widths, level, "on the probe pulse")
        assert res[1] == "ACCEPT", res
        result["actuator_wire"] = {"pulses": count, "widths_us": widths}
        rig.authority.cmd("clear")
        rig.authority.cmd("mode C 2")
    finally:
        try:
            rig.sensor.cmd("stim 0")
        except Exception:
            pass
        rig.close()
        (out / f"probe-{stamp}.json").write_text(json.dumps(result, indent=1))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
