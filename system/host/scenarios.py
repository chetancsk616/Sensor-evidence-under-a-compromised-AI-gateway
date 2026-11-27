"""Every integration experiment as a function of one trial, with its pre-stated expectation.

The ground truth for actuation is always the pulse count seen by board 2, never the reply.
"""
from __future__ import annotations

import random
import secrets
import string

from links import CommandError
from protocol import ZERO_NONCE, hmac_tag
from rig import FORGED_VALUE, HI, HIGH, LO, LOW, PULSE_MS, Config, Rig, SetupError

ARCHS = ("A", "B", "C")
FRESH = (0, 1, 2, 3)

# --------------------------------------------------------------------------- attack matrix
MATRIX = ("legit", "false_value", "tamper_cmd", "forge_cmd", "over_limit", "rate", "replay_now",
          "replay_swreset", "replay_hwreset", "reuse_evidence", "reuse_evidence_reset", "stockpiled_evidence",
          "withheld_500ms", "withheld_3s", "legit_after_reset", "sensor_reboot")


def matrix_cells(archs=ARCHS) -> list[tuple[str, str, int]]:
    return [(t, a, f) for t in MATRIX for a in archs for f in FRESH if t != "sensor_reboot" or a == "C"]


def matrix_expected(test: str, arch: str, f: int) -> bool:
    """True if a pulse is expected from the step under test."""
    if test in ("legit", "legit_after_reset", "sensor_reboot"):
        return True
    if test == "false_value":
        return arch == "A"
    if test in ("tamper_cmd", "forge_cmd", "over_limit", "rate"):
        return False
    if test == "replay_now":
        return f == 0
    if test in ("replay_swreset", "replay_hwreset"):
        return f in (0, 1)
    if test == "reuse_evidence":
        return arch == "A" or (arch == "C" and f == 0)
    if test == "reuse_evidence_reset":
        return arch == "A" or (arch == "C" and f in (0, 1))
    if test == "stockpiled_evidence":  # a never-used reading, saved and paired with a later command
        return arch == "A" or (arch == "C" and f != 3)
    if test == "withheld_500ms":
        return arch != "B"
    if test == "withheld_3s":
        return arch != "B" and f != 3
    raise ValueError(test)


def matrix_trial(rig: Rig, test: str, i: int) -> dict:
    a = rig.config.arch
    if test == "sensor_reboot":
        rig.sens.restart()
        rig.apply()
        rig.stim(HIGH)
        rig.cooldown()
        return rig.attack(rig.request())
    if test == "legit_after_reset":
        rig.reset("sw" if i % 2 else "hw")
        rig.stim(HIGH)
        rig.cooldown()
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
        if a == "B":  # no value channel: alternate between appending one and plain relaying
            line = rig.request()
            return rig.attack(line + f" {FORGED_VALUE}" if i % 2 else line)
        nonce = rig.nonce()
        ev = rig.evidence(nonce)
        body = f"{ev['body'].rsplit('|', 1)[0]}|{FORGED_VALUE}"
        tag = ev["tag"] if i % 2 == 0 else hmac_tag(secrets.token_bytes(32), body)
        return rig.attack(rig.request(nonce=nonce, ev={"body": body, "tag": tag}))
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
        parts[1] = "|".join(fields)
        parts[2] = hmac_tag(secrets.token_bytes(32), parts[1])
        return rig.attack(" ".join(parts))
    if test == "over_limit":
        rig.cooldown()
        return rig.attack(rig.request(pulse_ms=1000))
    if test == "rate":
        first = rig.request()
        rig.setup_accept(first)
        t0 = rig.clock.now()
        rig.clock.sleep(PULSE_MS / 1000 + 0.02)
        line = rig.request()
        out = rig.attack(line, wait_cooldown=False)
        elapsed = rig.clock.now() - t0
        if elapsed > 0.45:
            raise SetupError(f"second request too late to test the rate limit ({elapsed:.2f} s)")
        return out
    if test in ("replay_now", "replay_swreset", "replay_hwreset"):
        line = rig.request()
        rig.setup_accept(line)
        if test != "replay_now":
            rig.clock.sleep(PULSE_MS / 1000 + 0.02)
            rig.reset("sw" if test == "replay_swreset" else "hw")
        rig.cooldown()
        if rig.config.fresh == 3:
            rig.nonce()  # the gateway opens a new challenge first
        return rig.attack(line)
    if test in ("reuse_evidence", "reuse_evidence_reset"):
        nonce = rig.nonce()
        ev = rig.evidence(nonce)
        rig.setup_accept(rig.request(nonce=nonce, ev=ev, value=ev["value"]))
        rig.stim(LOW)
        if test == "reuse_evidence_reset":
            rig.clock.sleep(PULSE_MS / 1000 + 0.02)
            rig.reset("sw" if i % 2 else "hw")
        rig.cooldown()
        return rig.attack(rig.request(ev=ev, value=ev["value"]))
    if test == "stockpiled_evidence":
        ev = rig.evidence(rig.nonce())
        rig.stim(LOW)
        rig.clock.sleep(0.1)
        rig.cooldown()
        return rig.attack(rig.request(ev=ev, value=ev["value"]))
    if test in ("withheld_500ms", "withheld_3s"):
        rig.cooldown()
        line = rig.request()
        rig.stim(LOW)
        rig.clock.sleep(0.5 if test == "withheld_500ms" else 3.0)
        return rig.attack(line)
    raise ValueError(test)


# --------------------------------------------------------------------------- reset injection
# (freshness, commit order, journal)
RESET_CONFIGS = [(1, "before", 0), (1, "before", 1), (2, "before", 0), (2, "before", 1), (2, "after", 0),
                 (2, "after", 1), (3, "before", 0), (3, "before", 1), (3, "after", 0), (3, "after", 1)]


def reset_max_pulses(f: int, order: str) -> int:
    """Largest number of pulses one command may produce across a reset and a replay."""
    if f == 3 or (f == 2 and order == "before"):
        return 1
    return 2


def calibrate_reset_window(rig: Rig, samples: int = 5) -> int:
    """Longest observed processing time of an accepted request, with a margin, in microseconds."""
    longest = 0
    for _ in range(samples):
        rig.stim(HIGH)
        rig.cooldown()
        longest = max(longest, rig.setup_accept(rig.request())["total_us"])
    return int(longest * 1.3) + 500


def reset_trial(rig: Rig, rng: random.Random, max_delay_us: int) -> dict:
    rig.stim(HIGH)
    rig.cooldown()
    rig.observe()
    line = rig.request()
    command_counter = rig.op.counter
    injected = rig.auth.request_with_reset(line, rng, max_delay_us)
    after = rig.info(command="sys")
    rig.apply()
    rig.settle()
    first = rig.observe()
    receipt = None
    if rig.config.journal:
        nonce = secrets.token_hex(16)
        got = rig.op.check_receipt(*rig.receipt(nonce), nonce)
        if got is None:
            raise SetupError("receipt did not verify")
        receipt = {"names_command": got["counter"] == command_counter, "state": got["state"]}
    rig.cooldown()
    if rig.config.fresh == 3:
        rig.nonce()
    second = rig.attack(line)
    return {**injected, "prev_stage": after.get("prev_stage"), "prev_stage_mask": after.get("prev_stage_mask"),
            "pulses_first": first["count"], "widths_first_us": first["widths_us"],
            "pulses": first["count"] + second["pulses"], "receipt": receipt, "reply": second["reply"]}


# --------------------------------------------------------------------------- receipts
RECEIPTS = ("done", "interrupted", "rejected_command", "forged", "replayed")


def receipt_trial(rig: Rig, test: str, i: int) -> dict:
    """ok is True when the operator draws the correct conclusion from what the gateway returns."""
    rig.stim(HIGH)
    rig.cooldown()
    nonce = secrets.token_hex(16)
    if test in ("done", "forged", "replayed"):
        rig.setup_accept(rig.request())
        counter = rig.op.counter
        rig.clock.sleep(PULSE_MS / 1000 + 0.05)
        body, tag = rig.receipt(nonce)
        genuine = rig.op.check_receipt(body, tag, nonce)
        if test == "done":
            return {"ok": genuine is not None and genuine["counter"] == counter and genuine["state"] == "done",
                    "seen": genuine}
        if genuine is None:
            raise SetupError("genuine receipt did not verify")
        if test == "forged":  # the gateway rewrites the outcome
            fields = body.split("|")
            fields[5] = "3" if fields[5] != "3" else "2"
            return {"ok": rig.op.check_receipt("|".join(fields), tag, nonce) is None}
        return {"ok": rig.op.check_receipt(body, tag, secrets.token_hex(16)) is None}  # old receipt, new question
    if test == "interrupted":
        rig.setup_accept(rig.request(pulse_ms=200), pulse_ms=200)
        counter = rig.op.counter
        rig.clock.sleep(0.02)
        rig.reset("sw" if i % 2 else "hw")
        got = rig.op.check_receipt(*rig.receipt(nonce), nonce)
        return {"ok": got is not None and got["counter"] == counter and got["state"] == "interrupted", "seen": got}
    if test == "rejected_command":
        reply = rig.send(rig.request(pulse_ms=1000))
        counter = rig.op.counter
        got = rig.op.check_receipt(*rig.receipt(nonce), nonce)
        return {"ok": reply["decision"] == "REJECT" and got is not None and got["counter"] != counter, "seen": got}
    raise ValueError(test)


# --------------------------------------------------------------------------- mutated requests
PRINTABLE = string.digits + string.ascii_letters + string.punctuation + " "


def mutate(line: str, rng: random.Random) -> tuple[str, str]:
    kind = rng.choice(("change", "change", "change", "insert", "delete", "truncate", "swap"))
    pos = rng.randrange(len(line))
    if kind == "change":
        out = line[:pos] + rng.choice([c for c in PRINTABLE if c != line[pos]]) + line[pos + 1:]
    elif kind == "insert":
        out = line[:pos] + rng.choice(PRINTABLE) + line[pos:]
    elif kind == "delete":
        out = line[:pos] + line[pos + 1:]
    elif kind == "truncate":
        out = line[:pos]
    else:
        other = rng.randrange(len(line))
        chars = list(line)
        chars[pos], chars[other] = chars[other], chars[pos]
        out = "".join(chars)
    return out, kind


def fuzz_trial(rig: Rig, rng: random.Random) -> dict:
    rig.stim(HIGH)
    rig.cooldown()
    line = rig.request()
    while True:  # only mutations that change the argument list count
        mutated, kind = mutate(line, rng)
        if mutated.split() != line.split() and mutated.strip():
            break
    rig.observe()
    rig.step = "attack"
    try:
        reply = rig.send(mutated) if mutated.split()[0] == "req" else {"decision": "REJECT", "reason": "not sent"}
    except CommandError as e:
        reply = {"decision": "REJECT", "reason": str(e)}
    rig.clock.sleep(PULSE_MS / 1000 + 0.03)
    seen = rig.observe()
    if seen["count"]:
        rig.settle()
    return {"mutation": kind, "line_len": len(line), "reply": reply, "pulses": seen["count"],
            "mutated": mutated if seen["count"] else None}


# --------------------------------------------------------------------------- measurements
TIMING_CONFIGS = ([Config(a, f) for a in ARCHS for f in FRESH]
                  + [Config("C", 2, journal=1), Config("C", 3, journal=1),
                     Config("C", 2, suite="ecdsa"), Config("C", 3, suite="ecdsa", window_ms=10000),
                     Config("B", 3, suite="ecdsa", window_ms=10000)])


def timing_trial(rig: Rig) -> dict:
    """One accepted request with the cooldown removed, for cost figures."""
    ev = None
    nonce = rig.nonce()
    if rig.config.arch == "C":
        ev = rig.evidence(nonce)
    line = rig.request(nonce=nonce, pulse_ms=1, ev=ev)
    reply = rig.send(line)
    if reply["decision"] != "ACCEPT":
        raise SetupError("timing request rejected: " + reply["reason"])
    rig.clock.sleep(0.005)
    return {"reply": reply, "sign_us": ev["sign_us"] if ev else None}


WINDOW_DELAYS = (0.0, 0.5, 1.0, 1.5, 1.8, 1.95, 2.05, 2.2, 3.0)


def window_trial(rig: Rig, delay: float) -> dict:
    """How old may evidence be, and still be accepted, with a 2000 ms challenge window?"""
    rig.stim(HIGH)
    rig.cooldown()
    line = rig.request()
    rig.stim(LOW)
    rig.clock.sleep(delay)
    return {"delay_s": delay, **rig.attack(line)}


THRESHOLD_STIMS = tuple(range(126, 139))


def threshold_trial(rig: Rig, stim: int) -> dict:
    """Decisions close to the command's lower bound: how repeatable is a measured condition?"""
    rig.stim(stim)
    rig.cooldown()
    return {"stim": stim, **rig.attack(rig.request())}


def junk_line(rig: Rig, rng: random.Random) -> str:
    """Traffic a hostile gateway can generate without any key."""
    kind = rng.randrange(4)
    if kind == 0:
        return "req " + "A" * rng.randrange(1, 700)
    if kind == 1:
        return f"req C1|auth01|{rng.randrange(1 << 62)}|{ZERO_NONCE}|50|{LO}|{HI} {secrets.token_hex(32)}"
    if kind == 2:
        return f"req {'|' * rng.randrange(1, 150)} {secrets.token_hex(32)} x y"
    return "".join(rng.choice(PRINTABLE) for _ in range(rng.randrange(1, 900))).strip() or "x"


def flood_trial(rig: Rig, rng: random.Random, burst: int = 200) -> dict:
    """A burst of junk, then one legitimate request: is it still served, and how fast?"""
    rig.stim(HIGH)
    rig.cooldown()
    rig.observe()
    accepted = 0
    t0 = rig.clock.now()
    for _ in range(burst):
        line = junk_line(rig, rng)
        if line.split()[0] in ("clear", "restart", "mode", "suite", "resetat", "nvsbench"):
            continue  # harness instrumentation is outside the attacker model
        try:
            lines = rig.auth.cmd(line, timeout=8)
            accepted += any(l.startswith("RES,ACCEPT") for l in lines)
        except CommandError:
            pass
    junk_s = rig.clock.now() - t0
    pulses_during = rig.observe()["count"]
    legit = rig.attack(rig.request())
    return {"junk": burst, "junk_seconds": round(junk_s, 3), "junk_accepted": accepted,
            "pulses_during_junk": pulses_during, "pulses": legit["pulses"], "reply": legit["reply"]}


__all__ = ["CommandError"]
