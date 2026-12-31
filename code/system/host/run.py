"""Run integration experiments on the boards or on the simulator.

  python run.py --sim --tag sil
  python run.py --auth COM6 --sensor COM18
  python run.py --auth COM6 --sensor COM18 --resume ../runs/<folder>

Every trial is appended to trials.jsonl at once. A broken link never ends the run silently: the
trial is marked invalid, the ports are reopened and the trial is repeated. An interrupted run
continues with --resume.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import random
import secrets
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import keys as keymod  # noqa: E402
import scenarios as S  # noqa: E402
from links import SIM_LIBRARY, BoardError, CommandError, SerialLink, SimWorld, WallClock  # noqa: E402
from manifest import build_manifest  # noqa: E402
from protocol import Operator  # noqa: E402
from rig import HIGH, Config, Rig, SetupError  # noqa: E402

MAX_ATTEMPTS = 3
MAX_CONSECUTIVE_INVALID = 12
PHASES = ("matrix", "reset", "receipts", "fuzz", "timing", "window", "threshold", "flood", "nvs")
# trials per cell or configuration
DEFAULTS = {"matrix": 30, "reset": 500, "receipts": 50, "fuzz": 3000, "timing": 500, "window": 30,
            "threshold": 100, "flood": 30, "nvs": 2000}
TRIAL_ERRORS = (SetupError, BoardError, CommandError, StopIteration, ValueError, KeyError, IndexError)


def plan(phases: list[str], counts: dict, suite: str) -> list[dict]:
    """The ordered list of groups: each has a key, a configuration and a number of trials."""
    groups = []

    def add(phase, name, config, n, **extra):
        key = "/".join([phase, name, config.arch, str(config.fresh), config.suite, config.order, str(config.journal)])
        groups.append({"key": key, "phase": phase, "name": name, "config": config, "n": n, **extra})

    for p in phases:
        n = counts[p]
        if p == "matrix":
            for test, a, f in S.matrix_cells():
                # ECDSA checks take about half a second here, longer than the default challenge window.
                window = 10000 if suite == "ecdsa" else 2000
                # Not meaningful at this speed: the delay tests depend on the 2 s window, and checking
                # two signatures outlasts the 500 ms cooldown that the rate test must fall inside.
                if suite == "ecdsa" and (test.startswith("withheld") or test == "rate"):
                    continue
                add(p, test, Config(a, f, suite=suite, window_ms=window), n)
        elif p == "reset":
            for f, order, journal in S.RESET_CONFIGS:
                add(p, "reset", Config("C", f, order=order, journal=journal), n)
        elif p == "receipts":
            for test in S.RECEIPTS:
                add(p, test, Config("C", 3, journal=1), n)
        elif p == "fuzz":
            for f in (2, 3):
                add(p, "mutation", Config("C", f), n // 2)
        elif p == "timing":
            for c in S.TIMING_CONFIGS:
                add(p, "timing", Config(**{**c.as_dict(), "cooldown_ms": 0}), n if c.suite == "hmac" else max(1, n // 5))
        elif p == "window":
            for d in S.WINDOW_DELAYS:
                add(p, f"delay_{d}", Config("C", 3), n, delay=d)
        elif p == "threshold":
            for arch in ("B", "C"):
                for stim in S.THRESHOLD_STIMS:
                    add(p, f"stim_{stim}", Config(arch, 3), n, stim=stim)
        elif p == "flood":
            add(p, "flood", Config("C", 2), n)
            add(p, "flood", Config("C", 3), n)
        elif p == "nvs":
            add(p, "nvsbench", Config("C", 2), 1, writes=n)
    return groups


def run_one(rig: Rig, g: dict, i: int, rng: random.Random, cache: dict) -> dict:
    p = g["phase"]
    if p == "matrix":
        out = S.matrix_trial(rig, g["name"], i)
        out["expected"] = S.matrix_expected(g["name"], rig.config.arch, rig.config.fresh)
        return out
    if p == "reset":
        if "reset_window" not in cache:
            cache["reset_window"] = S.calibrate_reset_window(rig)
            rig.clear()
        out = S.reset_trial(rig, rng, cache["reset_window"])
        out["max_delay_us"] = cache["reset_window"]
        out["max_pulses"] = S.reset_max_pulses(rig.config.fresh, rig.config.order)
        return out
    if p == "receipts":
        return S.receipt_trial(rig, g["name"], i)
    if p == "fuzz":
        return S.fuzz_trial(rig, rng)
    if p == "timing":
        return S.timing_trial(rig)
    if p == "window":
        return S.window_trial(rig, g["delay"])
    if p == "threshold":
        return S.threshold_trial(rig, g["stim"])
    if p == "flood":
        return S.flood_trial(rig, rng)
    if p == "nvs":
        lines = rig.auth.cmd(f"nvsbench {g['writes']}", timeout=600)
        return {"write_us": [int(l.split(",")[1]) for l in lines if l.startswith("NVS,")]}
    raise ValueError(p)


def completed(trials: Path) -> Counter:
    done: Counter = Counter()
    seen = set()
    if trials.exists():
        for line in trials.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue  # a line cut short when the computer stopped
            if "invalid" not in r and (r["key"], r["i"]) not in seen:
                seen.add((r["key"], r["i"]))
                done[r["key"]] += 1
    return done


def execute(rig: Rig, groups: list[dict], outdir: Path, seed: int, log=print) -> dict:
    trials = outdir / "trials.jsonl"
    done = completed(trials)
    consecutive = 0
    totals = Counter()
    with trials.open("a", encoding="utf-8") as f:
        if f.tell() and not trials.read_bytes().endswith(b"\n"):
            f.write("\n")
        for k, g in enumerate(groups, 1):
            if done[g["key"]] >= g["n"]:
                continue
            cache: dict = {}
            started = False
            t_group = time.monotonic()
            for i in range(done[g["key"]], g["n"]):
                # Per-trial generator: a resumed run draws the same values as an uninterrupted one.
                for attempt in range(1, MAX_ATTEMPTS + 1):
                    rec = {"key": g["key"], "phase": g["phase"], "name": g["name"], "i": i, "attempt": attempt,
                           **g["config"].as_dict(), "t": datetime.now().astimezone().isoformat(timespec="seconds")}
                    rng = random.Random(f"{seed}/{g['key']}/{i}/{attempt}")
                    rig.step = None
                    try:
                        if not started:
                            rig.apply(g["config"])
                            rig.clear()
                            rig.stim(HIGH)  # a known source level, also after a resume
                            rig.settle()
                            started = True
                        rec.update(run_one(rig, g, i, rng, cache))
                    except TRIAL_ERRORS as e:
                        rec["invalid"] = f"{type(e).__name__}: {e}"
                        rec["failed_step"] = rig.step
                        if isinstance(e, BoardError):  # did anything move on the wire meanwhile?
                            try:
                                rig.clock.sleep(0.3)
                                rec["pulses_seen_at_failure"] = rig.observe()["count"]
                            except (BoardError, CommandError, KeyError):
                                pass
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                    if "invalid" not in rec:
                        consecutive = 0
                        totals["valid"] += 1
                        break
                    consecutive += 1
                    totals["invalid"] += 1
                    log(f"  invalid {g['key']} #{i}: {rec['invalid']}")
                    if consecutive >= MAX_CONSECUTIVE_INVALID:
                        raise SystemExit(f"ABORT: {consecutive} invalid trials in a row. "
                                         f"Fix the cause, then rerun with --resume {outdir}")
                    try:
                        rig.config = g["config"]
                        rig.recover()
                    except (BoardError, CommandError) as e:
                        log(f"  recovery failed: {e}")
                else:
                    totals["gave_up"] += 1
            log(f"[{k}/{len(groups)}] {g['key']}: {g['n']} trials ({time.monotonic() - t_group:.0f} s)")
    return dict(totals)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sim", action="store_true", help="use the simulator instead of boards")
    ap.add_argument("--auth", help="serial port of board 1")
    ap.add_argument("--sensor", help="serial port of board 2")
    ap.add_argument("--phases", default=",".join(PHASES))
    ap.add_argument("--suite", choices=("hmac", "ecdsa"), default="hmac", help="signature suite for the matrix")
    ap.add_argument("--scale", type=float, default=1.0, help="multiply all trial counts")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--tag", default="full")
    ap.add_argument("--resume", help="run folder to continue")
    args = ap.parse_args(argv)
    if not args.sim and not (args.auth and args.sensor):
        ap.error("give --auth and --sensor, or --sim")

    outdir = Path(args.resume) if args.resume else HERE.parent / "runs" / (
        f"{time.strftime('%Y%m%d-%H%M%S')}-{args.tag}")
    if args.resume:
        saved = json.loads((outdir / "manifest.json").read_text())
        if saved["simulated"] != args.sim:
            raise SystemExit("this run was started on the other kind of target")
        for name in ("phases", "scale", "suite"):
            setattr(args, name, saved["args"][name])
        args.seed = saved["seed"]
    seed = args.seed if args.seed is not None else secrets.randbelow(2**31)
    phases = [p for p in args.phases.split(",") if p]
    if unknown := set(phases) - set(PHASES):
        ap.error(f"unknown phases {unknown}")
    if args.sim:
        phases = [p for p in phases if p != "nvs"]  # flash timing means nothing on the simulator
    counts = {p: max(1, round(n * args.scale)) for p, n in DEFAULTS.items()}
    groups = plan(phases, counts, args.suite)
    random.Random(seed).shuffle(order := [g for g in groups if g["phase"] == "matrix"])
    groups = order + [g for g in groups if g["phase"] != "matrix"]

    if args.sim:
        keys = keymod.new_keys()
        keys = {k: bytes.fromhex(v) for k, v in keys.items()}
        world = SimWorld(keys)
        rig = Rig(world.authority, world.sensor, world, Operator(keys, first_counter=1000))
    else:
        if sys.platform == "win32":  # keep the laptop awake for the whole run
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
        keys = keymod.load()
        rig = Rig(SerialLink(args.auth), SerialLink(args.sensor), WallClock(), Operator(keys))
    rig.auth.hard_reset()
    rig.sens.hard_reset()
    rig.clock.sleep(1.0)

    outdir.mkdir(parents=True, exist_ok=bool(args.resume))
    manifest = build_manifest(args, seed, rig, [SIM_LIBRARY] if args.sim else [])
    name = f"manifest-resume-{time.strftime('%Y%m%d-%H%M%S')}.json" if args.resume else "manifest.json"
    (outdir / name).write_text(json.dumps(manifest, indent=1))

    totals = execute(rig, groups, outdir, seed, log=lambda m: print(m, flush=True))
    manifest.update(finished=datetime.now().astimezone().isoformat(timespec="seconds"), totals=totals,
                    reconnects=rig.auth.reconnects + rig.sens.reconnects, authority_end=rig.auth.cmd("sys"))
    (outdir / name).write_text(json.dumps(manifest, indent=1))
    print("DONE", outdir, totals)


if __name__ == "__main__":
    main()
