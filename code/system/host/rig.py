"""What the harness and the compromised gateway can do with the two boards."""
from __future__ import annotations

from dataclasses import asdict, dataclass

from links import CommandError
from protocol import ZERO_NONCE, Operator

HIGH, LOW = 200, 60  # DAC settings: about 3030 and 910 counts
LO, HI = 2000, 4095  # sensor condition carried in every command
PULSE_MS = 50
FORGED_VALUE = 3500
SETTLE = 0.60        # the firmware cooldown is 500 ms from the end of a pulse


class SetupError(Exception):
    """A prerequisite step did not behave, so the trial says nothing about the step under test."""


@dataclass
class Config:
    arch: str = "C"
    fresh: int = 3
    suite: str = "hmac"
    order: str = "before"
    journal: int = 0
    window_ms: int = 2000
    cooldown_ms: int = 500

    def as_dict(self) -> dict:
        return asdict(self)


class Rig:
    def __init__(self, auth, sensor, clock, operator: Operator) -> None:
        self.auth, self.sens, self.clock, self.op = auth, sensor, clock, operator
        self.config = Config()
        self.ready_at = 0.0
        self.step = None  # the kind of request last sent, kept for failed attempts
        self.level = None  # last source setting, restored after a recovery restarts the sensor board

    # -- harness instrumentation (outside the attacker's capability) ---------------------------
    def apply(self, config: Config | None = None) -> None:
        c = self.config = config or self.config
        self.op.suite = c.suite
        for line in (f"suite {c.suite}", f"mode {c.arch} {c.fresh}", f"order {c.order}", f"journal {c.journal}",
                     f"window {c.window_ms}", f"cooldown {c.cooldown_ms}"):
            self.auth.cmd(line)
        self.sens.cmd(f"suite {c.suite}")

    def clear(self) -> None:
        self.auth.cmd("clear")

    def stim(self, value: int) -> None:
        self.level = value
        self.sens.cmd(f"stim {value}")
        self.clock.sleep(0.02)

    def observe(self) -> dict:
        got = {}
        for line in self.sens.cmd("obs"):
            parts = line.split(",", 2)
            if parts[0] == "OBS":
                got[parts[1]] = parts[2]
        return {"count": int(got["count"]), "level": int(got["level"]),
                "widths_us": [int(w) for w in got["widths"].split(";") if w]}

    def info(self, link=None, command: str = "info") -> dict:
        lines = (link or self.auth).cmd(command)
        return {p[1]: p[2] for p in (l.split(",", 2) for l in lines) if p[0] == "INFO" and len(p) == 3}

    def cooldown(self) -> None:
        self.clock.sleep(self.ready_at - self.clock.now())

    def settle(self) -> None:
        self.ready_at = self.clock.now() + SETTLE

    def reset(self, kind: str) -> None:
        if kind == "sw":
            self.auth.restart()
        else:
            self.auth.hard_reset()
        self.apply()
        self.settle()

    def recover(self) -> None:
        """After a link failure: reopen both ports, restart both boards, restore the settings."""
        for link in (self.auth, self.sens):
            link.reconnect()
            link.hard_reset()
        self.apply()
        if self.level is not None:
            self.stim(self.level)
        self.settle()

    # -- what a gateway can do -------------------------------------------------------------------
    def nonce(self) -> str:
        if self.config.fresh != 3:
            return ZERO_NONCE
        return next(l for l in self.auth.cmd("chal") if l.startswith("CHAL,")).split(",")[1]

    def evidence(self, nonce: str) -> dict:
        line = next(l for l in self.sens.cmd(f"read {nonce}") if l.startswith("EV,"))
        _, body, tag, sign_us = line.split(",")
        return {"body": body, "tag": tag, "value": int(body.rsplit("|", 1)[1]), "sign_us": int(sign_us)}

    def request(self, nonce: str | None = None, pulse_ms: int = PULSE_MS, value: int | None = None,
                ev: dict | None = None, lo: int = LO, hi: int = HI) -> str:
        """A correctly relayed request carrying a validly signed operator command."""
        nonce = self.nonce() if nonce is None else nonce
        body, tag = self.op.command(nonce, pulse_ms, lo, hi)
        parts = ["req", body, tag]
        if self.config.arch == "A":
            parts.append(str(value if value is not None else self.evidence(nonce)["value"]))
        elif self.config.arch == "C":
            ev = ev or self.evidence(nonce)
            parts += [ev["body"], ev["tag"]]
        return " ".join(parts)

    def send(self, line: str) -> dict:
        t0 = self.clock.now()
        try:
            lines = self.auth.cmd(line, timeout=8)
        except CommandError as e:  # the firmware refused the line itself
            return {"decision": "REJECT", "reason": f"ERR {str(e).split('#ERR,')[-1]}", "bytes": len(line) + 1}
        rtt_ms = (self.clock.now() - t0) * 1000
        res = next(l for l in lines if l.startswith("RES,")).split(",")
        tim = next(l for l in lines if l.startswith("TIM,")).split(",")[1:]
        return {"decision": res[1], "reason": res[2], "total_us": int(res[3]), "value": int(res[4]),
                "store_us": int(res[5]), "stages_us": [int(t) for t in tim], "rtt_ms": round(rtt_ms, 3),
                "bytes": len(line) + 1}

    def receipt(self, nonce: str) -> tuple[str, str]:
        line = next(l for l in self.auth.cmd(f"receipt {nonce}") if l.startswith("RCPT,"))
        _, body, tag = line.split(",")
        return body, tag

    # -- trial building blocks -------------------------------------------------------------------
    def setup_accept(self, line: str, pulse_ms: int = PULSE_MS) -> dict:
        self.cooldown()
        self.step = "setup"
        reply = self.send(line)
        self.ready_at = self.clock.now() + pulse_ms / 1000 + SETTLE
        if reply["decision"] != "ACCEPT":
            raise SetupError("setup request rejected: " + reply["reason"])
        return reply

    def attack(self, line: str, wait_cooldown: bool = True) -> dict:
        """Send the step under test and measure what happened on the actuation wire."""
        if wait_cooldown:
            self.cooldown()
        if self.observe()["level"]:
            raise SetupError("actuation line already high")
        self.step = "attack"  # from here the observer counts only what this step causes
        reply = self.send(line)
        self.clock.sleep(PULSE_MS / 1000 + 0.03)
        seen = self.observe()
        if reply["decision"] == "ACCEPT" or seen["count"]:
            self.settle()
        return {"reply": reply, "pulses": seen["count"], "widths_us": seen["widths_us"]}
