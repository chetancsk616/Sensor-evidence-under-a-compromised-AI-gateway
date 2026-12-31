"""The tank runs of tank.py on the boards, with stricter bookkeeping. The level is imposed through
the sensor board's converter: this is not a tank and not a physical process.

    python hw_tank.py --auth COM12 --sensor COM6 --out results/<folder> --runs 1 --requests 60 \
        --true-fall 200 --told-fall 100 --configs "a;b" --relays "x;y"

tank.py decides what is sent; this file only watches. Pulses come from the actuator wire. A pulse
nobody asked for, a reply that disagrees with the wire, or a start after a latch stops everything. A
serial fault or an unexpected reset ends the run; it is logged, and after a pause the run is tried once
more from its beginning. Completed runs are skipped when the command is repeated.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SYSTEM = HERE.parent
sys.path[:0] = [str(HERE), str(SYSTEM / "host"), str(SYSTEM / "ml")]

import keys as keymod  # noqa: E402
import tank  # noqa: E402
from hw_common import Fault, Log, Rig, Stop, now, run_part  # noqa: E402

FIRMWARE = {"sensor": SYSTEM / "firmware/sensor/build/sys_sensor.bin",
            "authority": SYSTEM / "firmware/authority/build/esp32s3/sys_authority.bin"}


def fields(lines: list[str]) -> dict:
    return {p[1]: p[2] for p in (l.split(",", 2) for l in lines) if p[0] == "INFO"}


class Watched(tank.Run):
    """tank.Run unchanged in what it sends and counts; adds checks around it."""

    def __init__(self, rig: Rig, *args, **kwargs) -> None:
        self.rig, self.phase, self.sensor_boot = rig, 0, None
        self.read_rtt: list[float] = []
        super().__init__(rig, *args, wire=self._wire, **kwargs)

    def _wire(self) -> int:
        count, widths, level = self.rig.observe()
        if self.phase == 0:  # before the request: nothing may have happened
            if count or level:
                raise Stop(f"unexpected output before a request: {count} {widths}, level {level}")
        else:
            if level or count > 1:
                raise Stop(f"unexpected output after a request: {count} {widths}, level {level}")
            if count == 1:
                self.rig.judge(True, count, widths, level, "after a request")
        self.phase += 1
        return count

    def deliver(self, cmd, body: str, tag: str) -> bool:
        self.phase = 0
        mismatches = self.out["wire_mismatches"]
        accepted = super().deliver(cmd, body, tag)
        if self.out["wire_mismatches"] != mismatches or self.out["lost_replies"]:
            raise Stop(f"reply and wire disagree, or no reply: {self.out['wire_mismatches']} mismatches, "
                       f"{self.out['lost_replies']} lost")
        if self.config.get("monitor") == "failsafe" and self.mon["pulses_after_latch"]:
            raise Stop("a pulse after the fail-safe latch")
        return accepted

    def read(self, nonce: str):
        result = super().read(nonce)
        self.read_rtt.append(self.rig.sensor.last_rtt_ms)
        boot = int(result[0].split("|")[2]) >> 32
        expected = self.boot0 + self.rig.sensor.restarts - self.restarts0
        if boot != expected:
            raise Fault(f"sensor boot {boot}, expected {expected}: it reset without being asked")
        return result


def one_run(rig: Rig, config: str, relay: str, k: int, settings, keys: dict, volts, log: Log) -> dict:
    rig.authority.settings, rig.sensor.settings = [], ["timed 1"]
    rig.sensor.cmd("timed 1")
    rig.sensor.cmd("stim 200")
    rig.observe()
    rig.quiet("before a run")
    boot0 = int(fields(rig.sensor.cmd("sys"))["boot"])
    auth_boot0 = int(fields(rig.authority.cmd("info"))["boot"])
    before = (rig.wire_pulses, len(rig.glitches), rig.authority.restarts, rig.sensor.restarts,
              rig.resets_judged, len(rig.widths))
    Watched.boot0, Watched.restarts0 = boot0, rig.sensor.restarts
    started, t0 = now(), time.perf_counter()
    run = Watched(rig, config, relay, tank.run_seed(relay, k), settings, keys, volts.set)
    try:
        row = run.run()
    except Exception:
        log("partial_run", config=config, relay=relay, run=k, out=run.out, monitor=run.mon)
        raise
    rig.quiet("at the end of a run")
    info = fields(rig.authority.cmd("info"))
    auth_resets = rig.authority.restarts - before[2]
    if int(info["boot"]) != auth_boot0 + auth_resets:
        raise Fault(f"authority boot {info['boot']}, expected {auth_boot0 + auth_resets}: it reset without being asked")
    pulses = rig.wire_pulses - before[0]
    if pulses != row["pulses"]:
        raise Stop(f"{pulses} pulses on the wire, {row['pulses']} counted for requests")
    if run.config.get("monitor") == "failsafe" and (info["latched"] == "1") != (run.latched is True):
        raise Stop(f"latch in the authority ({info['latched']}) differs from what its replies said ({run.latched})")
    widths = rig.widths[before[5]:]
    rtt = sorted(run.read_rtt)
    return {"config": config, "relay": relay, "run": k, "started": started,
            "seconds": round(time.perf_counter() - t0, 1), "noise_bound": settings.noise, **row,
            "wire_pulses": pulses, "pulse_width_us": [min(widths), max(widths)] if widths else None,
            "authority_resets_asked": auth_resets, "sensor_resets_asked": rig.sensor.restarts - before[3],
            "reset_glitches": rig.glitches[before[1]:], "resets_judged": rig.resets_judged - before[4],
            "read_rtt_ms": {"n": len(rtt), "max": round(rtt[-1], 2), "over_20": sum(x > 20 for x in rtt)},
            "info_at_end": {k_: info[k_] for k_ in ("monitor", "sample_ms", "latched", "mon_observed",
                                                    "mon_pairs", "mon_contradictions", "mon_need_fall")}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auth", required=True)
    ap.add_argument("--sensor", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--requests", type=int, default=60)
    ap.add_argument("--true-fall", type=int, default=200)
    ap.add_argument("--told-fall", type=int, default=100)
    ap.add_argument("--configs", required=True)
    ap.add_argument("--relays", required=True)
    args = ap.parse_args()
    configs, relays = args.configs.split(";"), args.relays.split(";")
    if unknown := [c for c in configs if c not in tank.CONFIGS] + [r for r in relays if r not in tank.ALL_RELAYS]:
        ap.error(f"unknown names: {unknown}")
    out = Path(args.out)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    log = Log(out, f"session-{stamp}.events.jsonl")
    runs_file, failures = out / "runs.jsonl", Log(out, "failures.jsonl")
    done = set()
    if runs_file.exists():
        done = {(r["config"], r["relay"], r["run"])
                for r in map(json.loads, runs_file.read_text(encoding="utf-8").splitlines())}
    jobs = [(c, r, k) for k in range(args.runs) for r in relays for c in configs if (c, r, k) not in done]
    keys = keymod.load()
    rig = Rig(args.auth, args.sensor, log)
    status, state = 0, {}
    try:
        rig.authority.hard_reset()
        rig.sensor.hard_reset()
        rig.sensor.cmd("timed 1")
        rig.sensor.cmd("stim 0")
        time.sleep(1.0)
        rig.observe()

        def calibrate() -> None:
            volts = tank.Voltage(rig, random.Random(5))
            noise = math.ceil(max(abs(e) for e in volts.errors)) + 10
            (out / f"calibration-{stamp}.json").write_text(json.dumps(
                {"curve": volts.curve, "errors": volts.errors, "noise_used": noise}))
            if noise > 60 or volts.top < 3300:
                raise Stop(f"calibration outside limits: bound {noise}, top {volts.top:.0f}")
            state.update(volts=volts, noise=noise, full=int(min(tank.FULL, volts.top - 80)))
            print(f"calibration: error {min(volts.errors):.0f} to {max(volts.errors):.0f}, bound {noise}, "
                  f"full {state['full']}", flush=True)

        run_part("calibration", calibrate, rig, log)
        manifest = {"when": stamp, "args": vars(args),
                    "constants": dict(LIMIT=tank.LIMIT, DRIFT_PPM=tank.DRIFT_PPM, TAIL_MS=tank.TAIL_MS,
                                      SAMPLE_MS=tank.SAMPLE_MS_BOARDS, ANCHOR_EVERY_S=tank.ANCHOR_EVERY_S,
                                      PULSE_MS=tank.PULSE_MS, WINDOW_MS=tank.WINDOW_MS),
                    "noise_bound": state["noise"], "authority": rig.authority.cmd("sys"),
                    "sensor": rig.sensor.cmd("sys"),
                    "firmware_sha256": {n: hashlib.sha256(p.read_bytes()).hexdigest() for n, p in FIRMWARE.items()},
                    "git_head": subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True,
                                               text=True).stdout.strip(),
                    "working_tree_dirty": True}
        (out / f"manifest-{stamp}.json").write_text(json.dumps(manifest, indent=1))
        for i, (config, relay, k) in enumerate(jobs, 1):
            settings = tank.Settings(state["noise"], args.requests, args.true_fall, args.told_fall, state["full"])
            attempts = []

            def action() -> None:
                attempts.append(now())
                try:
                    row = one_run(rig, config, relay, k, settings, keys, state["volts"], log)
                except Exception as e:
                    failures("run_failed", config=config, relay=relay, run=k, attempt=len(attempts),
                             error=f"{type(e).__name__}: {e}")
                    raise
                row["attempts"] = len(attempts)
                with runs_file.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")
                m = row["monitor"]
                print(f"{i}/{len(jobs)} {config} / {relay} #{k}: unsafe {row['unsafe']}/{row['pulses']}, served "
                      f"{row['good_done']}/{row['good_offered']}, found {m['found']}, latched "
                      f"{m['latched_s'] is not None}, glitches {len(row['reset_glitches'])}/{row['resets_judged']}, "
                      f"{row['seconds']:.0f} s", flush=True)

            run_part(f"{config} / {relay} #{k}", action, rig, log, pause=5.0)
        print("DONE", flush=True)
    except Stop as e:
        failures("stopped", error=str(e))
        print(f"STOPPED: {e}", flush=True)
        status = 1
    finally:
        try:
            rig.sensor.cmd("stim 0")
        except Exception:
            pass
        rig.close()
    sys.exit(status)


if __name__ == "__main__":
    main()
