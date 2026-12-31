"""Board checks of wiring and monitor semantics (SPEC.md, "Rate monitor"), in small parts.

    python hw_check.py --auth COM12 --sensor COM6 --out results/<new folder> [--parts a,b,...]

The level is imposed through the sensor board's converter; nothing here is a tank. Every request to
actuate is judged on the actuator wire. Uses the test keys of host/keys.py.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "host"), str(HERE.parent / "ml")]

import keys as keymod  # noqa: E402
from hw_common import Log, Rig, Stop, run_part  # noqa: E402
from protocol import ZERO_NONCE, Operator, hmac_tag  # noqa: E402
from tank import LIMIT, Voltage  # noqa: E402

SAMPLE_MS = 20
HIGH, MID, LOW, BELOW = 3200, 2800, 2300, 1500


class Checks:
    def __init__(self, rig: Rig, log: Log, keys: dict) -> None:
        self.rig, self.log, self.keys = rig, log, keys
        self.op = Operator(keys)
        self.volts = None
        self.noise = 60
        self.results: list[dict] = []

    # -- pieces --------------------------------------------------------------------------------------
    def level(self, value: int) -> None:
        self.volts.set(value)
        time.sleep(0.05)

    def read(self, nonce: str = ZERO_NONCE) -> tuple[str, str]:
        f = next(l for l in self.rig.sensor.cmd(f"read {nonce}") if l.startswith("EV,")).split(",")
        return f[1], f[2]

    def setup(self, monitor: str = "off", guard: bool = True) -> None:
        a = self.rig.authority
        a.cmd("clear")
        self.rig.sensor.cmd("timed 1")
        for line in ("mode C 2", "order before", "cooldown 500", "screen 0",
                     f"guard 100 0 {self.noise} 100 100" if guard else "guard off",
                     "monitor off" if monitor == "off" else f"monitor {monitor} {SAMPLE_MS}"):
            a.cmd(line)

    def anchor(self) -> list[str]:
        nonce = next(l for l in self.rig.authority.cmd("chal") if l.startswith("CHAL,")).split(",")[1]
        body, tag = self.read(nonce)
        out = self.rig.authority.cmd(f"anchor {body} {tag}")
        self.rig.quiet("after an anchor")
        assert any(l == "ANC,ACCEPT,OK" for l in out), f"anchor refused: {out}"
        return out

    def request(self, ev: tuple[str, str] | None = None, lo: int = LIMIT, expect: str | None = None) -> dict:
        """One request; the wire decides whether the output rose and must agree with the reply."""
        time.sleep(0.6)  # past the cooldown
        cmd = self.op.command(ZERO_NONCE, 20, lo, 4095)
        line = f"req {cmd[0]} {cmd[1]}" + (f" {ev[0]} {ev[1]}" if ev else "")
        self.rig.quiet("before a request")
        out = self.rig.authority.cmd(line)
        time.sleep(0.08)
        count, widths, high = self.rig.observe()
        res = next(l for l in out if l.startswith("RES,")).split(",")
        got = {"accepted": res[1] == "ACCEPT", "reason": res[2], "value": int(res[4]), "pulses": count,
               "widths_us": widths, "cert_ms": None, "mon": None}
        for l in out:
            if l.startswith("CERT,"):
                got["cert_ms"] = int(l.split(",")[1])
            if l.startswith("MON,"):
                p = l.split(",")
                got["mon"] = {"result": p[1], "latched": p[2] == "1", "need": int(p[3]), "in_use": int(p[4])}
        self.rig.judge(got["accepted"], count, widths, high, f"({res[2]})")
        self.log("request", **got)
        self.results.append(got)
        if expect is not None:
            assert got["reason"] == expect, f"expected {expect}, got {got}"
        return got

    def info(self) -> dict:
        return {p[1]: p[2] for p in (l.split(",", 2) for l in self.rig.authority.cmd("info")) if p[0] == "INFO"}

    def contradiction(self) -> tuple[str, str]:
        """An anchor at HIGH, then two seconds later a reading 900 lower: far beyond 100 counts/s."""
        self.level(HIGH)
        self.anchor()
        time.sleep(2.0)
        self.level(LOW)
        return self.read()

    # -- parts ---------------------------------------------------------------------------------------
    def calibration(self) -> None:
        volts = Voltage(self.rig, random.Random(5))
        worst = max(abs(e) for e in volts.errors)
        noise = int(-(-worst // 1)) + 10
        rising = all(b[0] >= a[0] - 40 for a, b in zip(volts.curve, volts.curve[1:]))
        self.log("calibration", curve=volts.curve, errors=volts.errors, noise_bound=noise)
        if noise > 60 or volts.top < 3300 or not rising:
            raise Stop(f"calibration outside limits: largest error {worst:.0f}, top {volts.top:.0f}, "
                       f"rising {rising}")
        self.volts, self.noise = volts, noise
        self.rig.quiet("during calibration")
        print(f"      calibration: error {min(volts.errors):.0f} to {max(volts.errors):.0f}, bound {noise}, "
              f"top {volts.top:.0f}", flush=True)

    def wire_level(self) -> None:
        """Sensor GPIO25 -> authority input: the authority's own converter follows (path B, all refused)."""
        self.setup(guard=False)
        self.rig.authority.cmd("mode B 2")
        seen = []
        for step in (0, 60, 120, 180):
            self.rig.sensor.cmd(f"stim {step}")
            time.sleep(0.1)
            seen.append(self.request(lo=4095, expect="CONDITION")["value"])
        print(f"      authority input at converter steps 0, 60, 120, 180: {seen}", flush=True)
        assert all(b > a + 400 for a, b in zip(seen, seen[1:])), f"input does not follow the converter: {seen}"

    def wire_output(self) -> None:
        """Authority output -> sensor GPIO26: one accepted request, one pulse of 20 ms."""
        self.setup(guard=False)
        self.rig.authority.cmd("mode B 2")
        self.rig.sensor.cmd("stim 200")
        time.sleep(0.1)
        r = self.request(lo=500, expect="OK")
        print(f"      pulse width {r['widths_us']} us", flush=True)

    def baseline(self) -> None:
        self.setup("off")
        self.level(HIGH)
        self.anchor()
        r = self.request(self.read(), expect="OK")
        assert r["mon"] is None
        self.level(LOW)
        time.sleep(0.5)
        self.request(self.read(), expect="OK")  # monitor off: the contradiction changes nothing

    def observe_mode(self) -> None:
        self.setup("observe")
        r = self.request(self.contradiction(), expect="OK")
        assert r["mon"]["result"] == "VIOLATION" and not r["mon"]["latched"] and r["mon"]["in_use"] == 100

    def failsafe(self) -> None:
        self.setup("failsafe")
        r = self.request(self.contradiction(), expect="BOUND_VIOLATED")
        assert r["mon"]["result"] == "VIOLATION" and r["mon"]["latched"]
        self.level(HIGH)
        self.anchor()
        self.request(self.read(), expect="BOUND_VIOLATED")  # consistent readings change nothing

    def latch_persists(self) -> None:
        """Needs the latch from a fresh contradiction; then every kind of restart and other settings."""
        self.setup("failsafe")
        self.request(self.contradiction(), expect="BOUND_VIOLATED")
        self.level(HIGH)
        a = self.rig.authority
        for how in ("software restart", "reset line"):
            (a.restart if how == "software restart" else a.hard_reset)()
            for line in ("mode C 2", "cooldown 500", f"guard 100 0 {self.noise} 100 100", f"monitor failsafe {SAMPLE_MS}"):
                a.cmd(line)
            assert self.info()["latched"] == "1", f"latch lost after {how}"
            self.anchor()
            self.request(self.read(), expect="BOUND_VIOLATED")
        self.rig.sensor.restart()
        self.rig.sensor.cmd("timed 1")
        self.level(HIGH)
        self.anchor()
        self.request(self.read(), expect="BOUND_VIOLATED")
        a.cmd("monitor off")
        a.cmd("guard off")
        self.request(self.read(), expect="BOUND_VIOLATED")
        a.cmd("mode B 2")
        self.request(lo=500, expect="BOUND_VIOLATED")
        for line in ("mode C 2", f"guard 100 0 {self.noise} 100 100", f"monitor failsafe {SAMPLE_MS}", "monitor reset"):
            a.cmd(line)
        assert self.info()["latched"] == "0"
        self.anchor()
        self.request(self.read(), expect="OK")

    def adaptive(self) -> None:
        self.setup("adaptive")
        self.level(HIGH)
        self.anchor()
        time.sleep(1.0)
        self.level(LOW)
        ev = self.read()
        r = self.request(ev, expect="MARGIN")  # 300 counts of headroom no longer cover the raised rate
        assert r["mon"]["result"] == "VIOLATION" and not r["mon"]["latched"] and r["mon"]["in_use"] > 400
        print(f"      adaptive rate in use {r['mon']['in_use']} counts/s", flush=True)
        self.rig.authority.restart()
        for line in ("mode C 2", f"guard 100 0 {self.noise} 100 100", f"monitor adaptive {SAMPLE_MS}"):
            self.rig.authority.cmd(line)
        assert self.info()["mon_need_fall"] == "0"

    def replay_and_signature(self) -> None:
        self.setup("failsafe")
        self.level(HIGH)
        self.anchor()
        a = self.read()
        self.request(a, expect="OK")
        r = self.request(a, expect="STALE_EV")
        assert r["mon"]["result"] == "DUPLICATE" and not r["mon"]["latched"]
        before = self.info()["mon_observed"]
        bad = (a[0][:-1] + ("0" if a[0][-1] != "0" else "1"), a[1])
        self.request(bad, expect="BAD_EV_TAG")
        assert self.info()["mon_observed"] == before

    def late_reading(self) -> None:
        """A reading delivered after a newer one is refused as stale but still compared."""
        self.setup("failsafe")
        self.level(MID)
        self.anchor()
        time.sleep(0.2)
        self.level(HIGH + 200)
        high = self.read()
        time.sleep(2.0)
        self.level(MID - 100)
        low = self.read()
        r = self.request(low, expect="OK")
        assert not r["mon"]["latched"]
        r = self.request(high, expect="STALE_EV")
        assert r["mon"]["result"] == "VIOLATION" and r["mon"]["latched"]

    def old_boot(self) -> None:
        self.setup("failsafe")
        self.level(HIGH)
        old = self.read()
        self.rig.sensor.restart()
        self.rig.sensor.cmd("timed 1")
        self.level(LOW)
        self.anchor()
        r = self.request(old)
        assert r["mon"]["result"] == "NOT_USED" and not r["mon"]["latched"] and not r["accepted"]

    def clock(self) -> None:
        """What a faulty node could sign: one sequence number with two readings (signed here with the test key)."""
        self.setup("failsafe")
        self.level(HIGH)
        self.anchor()
        a = self.read()
        self.request(a, expect="OK")
        f = a[0].split("|")
        f[4] = str(int(f[4]) - 1)
        body = "|".join(f)
        r = self.request((body, hmac_tag(self.keys["ev_hmac"], body)), expect="STALE_EV")
        assert r["mon"]["result"] == "CLOCK" and r["mon"]["latched"]

    def between_samples(self) -> None:
        """The limit of observation: the level dips below the limit between two samples."""
        self.setup("failsafe")
        self.level(MID)
        self.anchor()
        before = self.read()
        self.level(BELOW)
        r = self.request(before, expect="OK")  # the output rises while the imposed level is below the limit
        self.level(MID)
        time.sleep(1.0)
        r = self.request(self.read(), expect="OK")
        assert r["mon"]["result"] == "CONSISTENT" and not r["mon"]["latched"]

    def withheld(self) -> None:
        """The readings that would show the fall are never delivered."""
        self.setup("failsafe")
        self.level(HIGH)
        self.anchor()
        for _ in range(3):
            self.level(HIGH)
            high = self.read()
            time.sleep(1.0)
            self.level(BELOW)
            r = self.request(high, expect="OK")  # below the limit again, and no contradiction
            assert not r["mon"]["latched"]
            self.level(HIGH)
            time.sleep(1.0)


PARTS = ("calibration", "wire_level", "wire_output", "baseline", "observe_mode", "failsafe", "latch_persists",
         "adaptive", "replay_and_signature", "late_reading", "old_boot", "clock", "between_samples", "withheld")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auth", required=True)
    ap.add_argument("--sensor", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--parts", help="comma-separated; calibration is always run first")
    args = ap.parse_args()
    wanted = ["calibration"] + [p for p in (args.parts.split(",") if args.parts else PARTS) if p != "calibration"]
    if unknown := [p for p in wanted if p not in PARTS]:
        ap.error(f"unknown parts: {unknown}")
    out = Path(args.out)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    log = Log(out, f"check-{stamp}.events.jsonl")
    rig = Rig(args.auth, args.sensor, log)
    checks = Checks(rig, log, keymod.load())
    done, status = {}, 0
    try:
        rig.authority.hard_reset()
        rig.sensor.hard_reset()
        rig.sensor.cmd("timed 1")
        rig.sensor.cmd("stim 0")
        time.sleep(1.0)
        count, widths, level = rig.observe()
        log("pulses_during_startup", count=count, widths_us=widths, level=level)
        if count or level:
            raise Stop(f"output activity at start-up: {count} {widths} {level}")
        log("identity", authority=rig.authority.cmd("sys") + rig.authority.cmd("info"), sensor=rig.sensor.cmd("sys"))
        for name in wanted:
            start = len(checks.results)
            run_part(name, getattr(checks, name), rig, log)
            done[name] = checks.results[start:]
        rig.quiet("at the end")
    except Stop as e:
        print(f"STOPPED: {e}", flush=True)
        status = 1
    finally:
        try:
            rig.sensor.cmd("stim 0")
        except Exception:  # the link may be what failed
            pass
        rig.close()
    summary = {"when": stamp, "ports": {"authority": args.auth, "sensor": args.sensor}, "noise_bound": checks.noise,
               "parts_wanted": wanted, "parts_passed": list(done), "stopped": status,
               "requests": len(checks.results), "accepted": sum(r["accepted"] for r in checks.results),
               "wire_pulses_total": rig.wire_pulses, "widths_us": rig.widths,
               "authority_resets_judged": rig.resets_judged, "reset_glitches": rig.glitches, "results": done}
    (out / f"check-{stamp}.json").write_text(json.dumps(summary, indent=1))
    print(f"parts passed {len(done)}/{len(wanted)}; requests {summary['requests']}, accepted {summary['accepted']}, "
          f"wire pulses {rig.wire_pulses}, reset glitches {len(rig.glitches)} in {rig.resets_judged} "
          f"judged resets", flush=True)
    sys.exit(status)


if __name__ == "__main__":
    main()
