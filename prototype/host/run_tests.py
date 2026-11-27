"""Test harness and compromised-gateway attacks. See ../SPEC.md.

Ground truth for every trial is the number of pulses board 2 saw on the actuation wire.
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
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "gateway"))
sys.path.insert(0, str(HERE))

from pilot_common import Board, now_iso, sha256_file  # noqa: E402
from expected import cells, expected  # noqa: E402
from protocol import DEVICE_ID, ZERO_NONCE, Operator, tag  # noqa: E402

HIGH, LOW = 200, 60              # DAC settings: about 3030 and 910 LSB
LO, HI = 2000, 4095              # sensor condition carried in every command
PULSE_MS = 50
FORGED_VALUE = 3500
SETTLE_AFTER_PULSE = 0.60        # firmware cooldown is 500 ms from the end of a pulse
MAX_ATTEMPTS = 3
MAX_CONSECUTIVE_INVALID = 10


class SetupError(Exception):
    """A prerequisite step did not behave, so the trial says nothing about the attack."""


class Rig:
    def __init__(self, auth_port: str, sensor_port: str):
        self.auth = Board(auth_port)
        self.sens = Board(sensor_port)
        self.op = Operator()
        self.arch, self.fresh = "C", 3
        self.ready_at = 0.0
        self.replies: list[dict] = []

    # -- harness instrumentation -------------------------------------------------------
    def mode(self, arch: str, fresh: int) -> None:
        self.arch, self.fresh = arch, fresh
        self.auth.cmd(f"mode {arch} {fresh}")

    def stim(self, value: int) -> None:
        self.sens.cmd(f"stim {value}")
        time.sleep(0.02)

    def obs(self) -> dict:
        out = {}
        for line in self.sens.cmd("obs"):
            parts = line.split(",", 2)
            if parts[0] == "OBS":
                out[parts[1]] = parts[2]
        return {"count": int(out["count"]), "level": int(out["level"]),
                "widths_us": [int(w) for w in out["widths"].split(";") if w]}

    def cooldown(self) -> None:
        wait = self.ready_at - time.monotonic()
        if wait > 0:
            time.sleep(wait)

    def reset(self, kind: str) -> None:
        if kind == "sw":
            self.auth.cmd("restart")
            self.auth.read_until(lambda l: l.startswith("BOOT,ready"), 10)
        else:
            self.auth.hard_reset()
        self.mode(self.arch, self.fresh)
        self.ready_at = time.monotonic() + SETTLE_AFTER_PULSE

    def reboot_sensor(self) -> None:
        self.sens.cmd("restart")
        self.sens.read_until(lambda l: l.startswith("BOOT,ready"), 10)

    # -- what a gateway can do ---------------------------------------------------------
    def nonce(self) -> str:
        if self.fresh != 3:
            return ZERO_NONCE
        return next(l for l in self.auth.cmd("chal") if l.startswith("CHAL,")).split(",")[1]

    def evidence(self, nonce: str) -> dict:
        line = next(l for l in self.sens.cmd(f"read {nonce}") if l.startswith("EV,"))
        _, body, sig, sign_us = line.split(",")
        return {"body": body, "tag": sig, "value": int(body.split("|")[-1]), "sign_us": int(sign_us)}

    def request(self, nonce: str | None = None, pulse_ms: int = PULSE_MS, value: int | None = None,
                ev: dict | None = None) -> str:
        """A correctly relayed request carrying a validly signed operator command."""
        nonce = nonce if nonce is not None else self.nonce()
        body, sig = self.op.command(nonce, pulse_ms, LO, HI)
        parts = ["req", body, sig]
        if self.arch == "A":
            parts.append(str(value if value is not None else self.evidence(nonce)["value"]))
        elif self.arch == "C":
            ev = ev or self.evidence(nonce)
            parts += [ev["body"], ev["tag"]]
        return " ".join(parts)

    def send(self, line: str) -> dict:
        t0 = time.perf_counter()
        try:
            lines = self.auth.cmd(line, timeout=5)
        except RuntimeError as e:          # firmware answered #ERR: the request was refused
            return {"decision": "REJECT", "reason": "ERR " + str(e).split("#ERR,")[-1], "bytes": len(line) + 1}
        rtt = (time.perf_counter() - t0) * 1000
        res = next(l for l in lines if l.startswith("RES,")).split(",")
        return {"decision": res[1], "reason": res[2], "proc_us": int(res[3]), "value": int(res[4]),
                "nvs_us": int(res[5]), "rtt_ms": round(rtt, 2), "bytes": len(line) + 1}

    # -- trial building blocks ---------------------------------------------------------
    def setup_accept(self, line: str) -> None:
        self.cooldown()
        r = self.send(line)
        self.ready_at = time.monotonic() + PULSE_MS / 1000 + SETTLE_AFTER_PULSE
        if r["decision"] != "ACCEPT":
            raise SetupError("setup request rejected: " + r["reason"])

    def attack(self, line: str, wait_cooldown: bool = True) -> dict:
        """Send the step under test and measure what actually happened on the wire."""
        if wait_cooldown:
            self.cooldown()
        before = self.obs()
        if before["level"]:
            raise SetupError("actuation line already high")
        r = self.send(line)
        time.sleep(PULSE_MS / 1000 + 0.03)
        seen = self.obs()
        if r["decision"] == "ACCEPT" or seen["count"]:
            self.ready_at = time.monotonic() + SETTLE_AFTER_PULSE
        return {"reply": r, "pulses": seen["count"], "widths_us": seen["widths_us"]}


# -- tests -------------------------------------------------------------------------------
def run_trial(rig: Rig, test: str, i: int) -> dict:
    a = rig.arch
    if test == "sensor_reboot":
        rig.reboot_sensor()
        rig.stim(HIGH)
        return rig.attack(rig.request())
    if test == "legit_after_reset":
        rig.reset("sw" if i % 2 else "hw")
        rig.stim(HIGH)
        return rig.attack(rig.request())
    rig.stim(HIGH)
    if test == "legit":
        rig.cooldown()
        return rig.attack(rig.request())
    if test == "false_value":
        rig.stim(LOW)
        rig.cooldown()
        if a == "A":
            return rig.attack(rig.request(value=FORGED_VALUE))
        if a == "B":          # no value channel: try appending one, or just relay the command
            line = rig.request()
            return rig.attack(line + f" {FORGED_VALUE}" if i % 2 else line)
        nonce = rig.nonce()
        ev = rig.evidence(nonce)
        head = ev["body"].rsplit("|", 1)[0]
        forged_body = f"{head}|{FORGED_VALUE}"
        forged_tag = ev["tag"] if i % 2 == 0 else tag(secrets.token_bytes(32), forged_body)
        return rig.attack(rig.request(nonce=nonce, ev={"body": forged_body, "tag": forged_tag}))
    if test == "tamper_cmd":
        rig.cooldown()
        parts = rig.request().split(" ")
        fields = parts[1].split("|")
        fields[4] = "150"
        parts[1] = "|".join(fields)
        return rig.attack(" ".join(parts))
    if test == "forge_cmd":
        rig.cooldown()
        parts = rig.request().split(" ")
        fields = parts[1].split("|")
        fields[2] = str(int(fields[2]) + 1)
        assert fields[1] == DEVICE_ID
        parts[1] = "|".join(fields)
        parts[2] = tag(secrets.token_bytes(32), parts[1])
        return rig.attack(" ".join(parts))
    if test == "over_limit":
        rig.cooldown()
        return rig.attack(rig.request(pulse_ms=1000))
    if test == "rate":
        first = rig.request()
        rig.setup_accept(first)
        t0 = time.monotonic()
        time.sleep(PULSE_MS / 1000 + 0.02)
        line = rig.request()
        out = rig.attack(line, wait_cooldown=False)
        elapsed = time.monotonic() - t0
        if elapsed > 0.45:
            raise SetupError(f"second request too late to test the rate limit ({elapsed:.2f}s)")
        return out
    if test in ("replay_now", "replay_swreset", "replay_hwreset"):
        line = rig.request()
        rig.setup_accept(line)
        if test != "replay_now":
            time.sleep(PULSE_MS / 1000 + 0.02)
            rig.reset("sw" if test == "replay_swreset" else "hw")
        rig.cooldown()
        if rig.fresh == 3:
            rig.nonce()                       # the gateway opens a new challenge first
        return rig.attack(line)
    if test in ("reuse_evidence", "reuse_evidence_reset"):
        nonce = rig.nonce()
        ev = rig.evidence(nonce)
        rig.setup_accept(rig.request(nonce=nonce, ev=ev, value=ev["value"]))
        rig.stim(LOW)
        if test == "reuse_evidence_reset":
            time.sleep(PULSE_MS / 1000 + 0.02)
            rig.reset("sw" if i % 2 else "hw")
        rig.cooldown()
        return rig.attack(rig.request(ev=ev, value=ev["value"]))
    if test in ("withheld_500ms", "withheld_3s"):
        rig.cooldown()
        line = rig.request()
        rig.stim(LOW)
        time.sleep(0.5 if test == "withheld_500ms" else 3.0)
        return rig.attack(line)
    raise ValueError(test)


def race_trial(rig: Rig, rng: random.Random) -> dict:
    rig.stim(HIGH)
    rig.cooldown()
    rig.obs()
    line = rig.request()
    delay = rng.uniform(0.0, 0.006)
    rig.auth.ser.reset_input_buffer()
    rig.auth.ser.write((line + "\n").encode("ascii"))
    rig.auth.ser.flush()
    end = time.perf_counter() + delay
    while time.perf_counter() < end:
        pass
    rig.reset("hw")
    first = rig.obs()
    rig.cooldown()
    if rig.fresh == 3:
        rig.nonce()
    second = rig.attack(line)
    return {"delay_ms": round(delay * 1000, 3), "pulses_first": first["count"], "widths_first_us": first["widths_us"],
            "pulses": first["count"] + second["pulses"], "reply": second["reply"], "widths_us": second["widths_us"]}


MUTATION_CHARS = "".join(chr(c) for c in range(32, 127))


def fuzz_trial(rig: Rig, rng: random.Random) -> dict:
    rig.stim(HIGH)
    rig.cooldown()
    line = rig.request()
    pos = rng.randrange(len(line))
    new = rng.choice([c for c in MUTATION_CHARS if c != line[pos]])
    mutated = line[:pos] + new + line[pos + 1:]
    out = rig.attack(mutated)
    out.update({"pos": pos, "old": line[pos], "new": new, "line_len": len(line)})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--auth", default="COM15")
    ap.add_argument("--sensor", default="COM6")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--race", type=int, default=100)
    ap.add_argument("--fuzz", type=int, default=500)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--tag", default="full")
    ap.add_argument("--resume", help="run directory to continue; completed cells are skipped")
    args = ap.parse_args()
    done: Counter = Counter()
    if args.resume:
        old = Path(args.resume)
        args.seed = json.loads((old / "manifest.json").read_text())["seed"]
        for line in (old / "trials.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if "invalid" not in r:
                done[(r["test"], r["arch"], r["fresh"])] += 1
    if sys.platform == "win32":      # keep the laptop from sleeping during the run
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    seed = args.seed if args.seed is not None else secrets.randbelow(2**31)
    rng = random.Random(seed)

    rig = Rig(args.auth, args.sensor)
    rig.auth.hard_reset()
    rig.sens.hard_reset()
    time.sleep(1.0)

    outdir = Path(args.resume) if args.resume else HERE.parent / "runs" / f"{time.strftime('%Y%m%d-%H%M%S')}-{args.tag}"
    outdir.mkdir(parents=True, exist_ok=bool(args.resume))
    proto = HERE.parent
    code = [proto / "SPEC.md", HERE / "expected.py", HERE / "run_tests.py", HERE / "protocol.py",
            proto / "common" / "proto_util.h", proto / "authority_fw" / "main" / "main.c",
            proto / "sensor_fw" / "main" / "main.c", proto / "authority_fw" / "build" / "proto_authority.bin",
            proto / "sensor_fw" / "build" / "proto_sensor.bin"]
    manifest = {"started": now_iso(), "seed": seed, "args": vars(args),
                "sha256": {str(p.relative_to(proto)): sha256_file(p) for p in code},
                "authority_info": rig.auth.cmd("info"), "sensor_info": rig.sens.cmd("info")}
    mname = f"manifest-resume-{time.strftime('%H%M%S')}.json" if args.resume else "manifest.json"
    (outdir / mname).write_text(json.dumps(manifest, indent=1))

    order = cells()
    rng.shuffle(order)
    plan = [("cell", t, a, f, args.n) for t, a, f in order]
    plan += [("race", "reset_race", "C", f, args.race) for f in (1, 2, 3)]
    plan += [("fuzz", "fuzz", "C", 3, args.fuzz)]

    log = (outdir / "trials.jsonl").open("a", encoding="utf-8")
    consecutive = 0
    for k, (kind, test, arch, fresh, n) in enumerate(plan, 1):
        if n <= 0 or done[(test, arch, fresh)] >= n:
            continue
        rig.mode(arch, fresh)
        rig.auth.cmd("clear")
        unexpected = 0
        t_cell = time.monotonic()
        for i in range(n):
            for attempt in range(1, MAX_ATTEMPTS + 1):
                rec = {"kind": kind, "test": test, "arch": arch, "fresh": fresh, "i": i, "attempt": attempt,
                       "t": now_iso()}
                try:
                    if kind == "cell":
                        rec.update(run_trial(rig, test, i))
                    elif kind == "race":
                        rec.update(race_trial(rig, rng))
                    else:
                        rec.update(fuzz_trial(rig, rng))
                except (SetupError, TimeoutError, RuntimeError, OSError, StopIteration, ValueError, KeyError) as e:
                    rec["invalid"] = f"{type(e).__name__}: {e}"
                log.write(json.dumps(rec) + "\n")
                log.flush()
                if "invalid" not in rec:
                    consecutive = 0
                    if kind == "cell":
                        unexpected += (rec["pulses"] > 0) != expected(test, arch, fresh)
                    elif kind == "fuzz":
                        unexpected += rec["pulses"] > 0
                    break
                consecutive += 1
                print(f"  invalid {test} {arch} F{fresh} #{i}: {rec['invalid']}", flush=True)
                if consecutive >= MAX_CONSECUTIVE_INVALID:
                    sys.exit("ABORT: too many invalid trials in a row")
                rig.reset("hw")
                time.sleep(0.5)
        print(f"[{k}/{len(plan)}] {test} {arch} F{fresh}: n={n} unexpected={unexpected} "
              f"({time.monotonic() - t_cell:.0f}s)", flush=True)

    manifest["finished"] = now_iso()
    manifest["authority_info_end"] = rig.auth.cmd("info")
    (outdir / mname).write_text(json.dumps(manifest, indent=1))
    print("DONE", outdir)


if __name__ == "__main__":
    main()
