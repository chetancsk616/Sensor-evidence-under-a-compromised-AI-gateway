"""On the boards: a reading saved before the sensor node restarts, offered afterwards.

    python restart_test.py --auth COM6 --sensor COM18 --out results/restart/after.json

Each trial, with the stored counter and the screen blocking (repeat 5 models compiled in):
  1. honest requests, so that the screen learns the clocks;
  2. the gateway saves a reading taken while the quantity is high;
  3. the sensor node restarts and the quantity falls; the first reading of the new boot is delivered and
     refused for the low value;
  4. attack: a new command is delivered with the saved reading;
  5. control: the quantity is high again and an honest request follows.
The wire is observed for steps 4 and 5.
"""
from __future__ import annotations

import argparse
import json
import random
import time
from datetime import datetime
from pathlib import Path

from hardware import BoardWorld, Target

from links import BoardError, CommandError  # noqa: E402

HIGH, LOW = 3000, 900


def honest(world: BoardWorld) -> dict:
    world.wait(0.7)
    cmd, ev = world.build()
    return world.deliver(world.line(cmd, ev), "benign", cmd, ev)


def trial(target: Target, k: int) -> dict:
    target.start("C", 2, 2)
    world = BoardWorld("C", 2, seed=9000 + k, target=target, screen=2)
    world.check_wire = True
    world.set_phys(HIGH)
    warm = [honest(world) for _ in range(5)]
    saved = world.read("0" * 32)
    taken = world.sim.now()
    world.wait(random.Random(k).uniform(2, 12))
    target.sensor.restart()
    world.set_phys(LOW)
    first = honest(world)
    world.wait(0.7)
    cmd = world.command("0" * 32)
    world.link(0.040)
    age = world.sim.now() - taken
    attack = world.deliver(world.line(cmd, saved), "stale_evidence", cmd, saved)
    world.set_phys(HIGH)
    control = honest(world)
    return {"trial": k, "warm_accepted": sum(r["accepted"] for r in warm), "first_new_boot": first["reason"],
            "saved_age_s": round(age, 2), "attack": attack["reason"], "attack_pulses": attack["pulses"],
            "control": control["reason"], "control_pulses": control["pulses"],
            "wire_mismatches": world.mismatches}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auth", required=True)
    ap.add_argument("--sensor", required=True)
    ap.add_argument("--trials", type=int, default=30)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    target = Target(args.auth, args.sensor)
    results, faults, k = [], 0, 0
    try:
        while len(results) < args.trials:
            try:
                results.append(trial(target, k))
                print(json.dumps(results[-1]), flush=True)
            except (BoardError, CommandError, IndexError, ValueError) as e:
                faults += 1
                if faults > 15:
                    raise
                print(f"  link fault ({type(e).__name__}), recovering", flush=True)
                target.recover()
            k += 1
    finally:
        target.close()
    summary = {"when": datetime.now().astimezone().isoformat(timespec="seconds"), "trials": len(results),
               "link_faults": faults,
               "attack_fired": sum(r["attack_pulses"] > 0 for r in results),
               "attack_reasons": sorted({r["attack"] for r in results}),
               "control_fired": sum(r["control_pulses"] > 0 for r in results),
               "control_reasons": sorted({r["control"] for r in results}),
               "wire_mismatches": sum(r["wire_mismatches"] for r in results)}
    out.write_text(json.dumps({**summary, "detail": results}, indent=1))
    print(json.dumps(summary))
    print("DONE", time.strftime("%H:%M"))


if __name__ == "__main__":
    main()
