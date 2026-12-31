"""Shared pieces of the monitor hardware checks: links that notice resets and log every exchange,
strict counting of pulses on the actuator wire, and a runner that works in small parts.

Stop immediately: a pulse nobody asked for, or a reply that disagrees with the wire.
Pause, log, retry the part once, then stop: a serial fault or an unexpected board reset.

One exception, agreed with the operator on 2026-12-01 after it was seen once: edges shorter than
GLITCH_US that show up at the first reading of the wire after a reset of the authority that was asked
for, with the wire low again, are logged and counted ("reset_glitch") and do not stop the session.
"""
from __future__ import annotations

import json
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SYSTEM = HERE.parent
sys.path.insert(0, str(SYSTEM / "host"))

from links import BoardError, CommandError, SerialLink  # noqa: E402

PULSE_US = 20000
WIDTH_SLACK_US = 500
GLITCH_US = 100


class Stop(Exception):
    """Something the session must not continue past: unexpected pulse, wire mismatch, bad calibration."""


class Fault(Exception):
    """A serial fault or a reset nobody asked for. The part may be tried once more after a pause."""


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


class Log:
    def __init__(self, folder: Path, name: str) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self.folder = folder
        self.file = (folder / name).open("a", encoding="utf-8")

    def __call__(self, kind: str, **data) -> None:
        self.file.write(json.dumps({"t": now(), "kind": kind, **data}) + "\n")
        self.file.flush()


class Board:
    """One board. Every command and reply is logged; any boot message outside a requested restart,
    and any link failure, becomes a Fault."""

    def __init__(self, name: str, port: str, log: Log) -> None:
        self.name, self.log = name, log
        self.link = SerialLink(port)
        self.settings: list[str] = []
        self.restarts = 0
        self.last_rtt_ms = 0.0
        self.on_reset = lambda: None

    def cmd(self, text: str, timeout: float = 15.0) -> list[str]:
        t0 = time.perf_counter()
        try:
            lines = self.link.cmd(text, timeout)
        except CommandError:
            self.log("command_error", board=self.name, cmd=text.split()[0])
            raise
        except BoardError as e:
            self.log("link_fault", board=self.name, cmd=text.split()[0], error=str(e)[:400])
            raise Fault(f"{self.name}: {e}") from e
        self.last_rtt_ms = (time.perf_counter() - t0) * 1000
        if text != "obs":
            self.log("cmd", board=self.name, cmd=text.split()[0], rtt_ms=round(self.last_rtt_ms, 3),
                     reply=[l for l in lines if l and not l.startswith(("TIM,", "EV,"))])
        if any(l.startswith("BOOT,") or "rst:0x" in l for l in lines):
            raise Fault(f"{self.name}: reset during '{text.split()[0]}'")
        return lines

    def restart(self) -> None:
        """A software restart that was asked for."""
        self.on_reset()
        try:
            self.link.restart()
        except BoardError as e:
            raise Fault(f"{self.name}: restart failed: {e}") from e
        self.restarts += 1
        self.log("restart", board=self.name)
        for line in self.settings:
            self.cmd(line)

    def hard_reset(self) -> None:
        """A reset through the EN line that was asked for."""
        self.on_reset()
        try:
            self.link.hard_reset()
        except BoardError as e:
            raise Fault(f"{self.name}: hard reset failed: {e}") from e
        self.restarts += 1
        self.log("hard_reset", board=self.name)

    def recover(self) -> None:
        self.link.reconnect(patience=60)
        self.hard_reset()


class Rig:
    """Both boards, shaped like the Target that tank.Run expects."""

    def __init__(self, auth: str, sensor: str, log: Log) -> None:
        self.log = log
        self.authority = Board("authority", auth, log)
        self.sensor = Board("sensor", sensor, log)
        self.level = 2600
        self.wire_pulses = 0
        self.widths: list[int] = []
        self.reset_open = False  # the authority was reset on request and the wire not yet read since
        self.resets_judged = 0
        self.glitches: list[dict] = []
        self.authority.on_reset = self._authority_reset
        # a sensor reset clears its pulse count: read the wire first, so nothing goes unseen
        self.sensor.on_reset = lambda: self.quiet("before a sensor reset")

    def _authority_reset(self) -> None:
        self.reset_open = True

    def now(self) -> float:
        return time.perf_counter()

    def sleep(self, seconds: float) -> None:
        if seconds > 0:
            time.sleep(seconds)

    def observe(self) -> tuple[int, list[int], int]:
        """Pulses seen on the actuator wire since the last call: count, widths in us, present level."""
        got = {p[1]: p[2] for p in (l.split(",", 2) for l in self.sensor.cmd("obs")) if p[0] == "OBS"}
        count, level = int(got["count"]), int(got["level"])
        widths = [int(x) for x in got["widths"].split(";") if x]
        after_reset, self.reset_open = self.reset_open, False
        self.resets_judged += after_reset
        if after_reset and count and not level and count == len(widths) and max(widths) < GLITCH_US:
            self.glitches.append({"t": now(), "count": count, "widths_us": widths})
            self.log("reset_glitch", count=count, widths_us=widths)
            return 0, [], 0
        self.wire_pulses += count
        self.widths += widths
        if count or level:
            self.log("wire", count=count, widths_us=widths, level=level)
        return count, widths, level

    def quiet(self, where: str) -> None:
        count, widths, level = self.observe()
        if count or level:
            raise Stop(f"unexpected output {where}: {count} pulse(s) {widths}, level {level}")

    def judge(self, accepted: bool, count: int, widths: list[int], level: int, where: str) -> None:
        """The wire must show exactly one pulse of the commanded width if accepted, else nothing."""
        if count != int(accepted) or level:
            raise Stop(f"wire disagrees with reply {where}: accepted={accepted}, {count} pulse(s) {widths}, "
                       f"level {level}")
        if accepted and (len(widths) != 1 or abs(widths[0] - PULSE_US) > WIDTH_SLACK_US):
            raise Stop(f"pulse width wrong {where}: {widths}")

    def close(self) -> None:
        self.authority.link.close()
        self.sensor.link.close()


def run_part(name: str, action, rig: Rig, log: Log, pause: float = 3.0, retry_pause: float = 30.0) -> bool:
    """Runs one part; after a Fault pauses, resets both boards and tries it once more."""
    for attempt in (1, 2):
        time.sleep(pause if attempt == 1 else retry_pause)
        log("part_start", part=name, attempt=attempt)
        try:
            if attempt == 2:
                rig.authority.recover()
                rig.sensor.recover()
                rig.sensor.cmd("stim 0")
                time.sleep(1.0)
                rig.observe()  # reset activity is recorded in the log, then judged from here on
            action()
            log("part_pass", part=name, attempt=attempt)
            print(f"PASS  {name}" + (" (second attempt)" if attempt == 2 else ""), flush=True)
            return True
        except Fault as e:
            log("part_fault", part=name, attempt=attempt, error=str(e)[:500])
            print(f"FAULT {name}, attempt {attempt}: {e}", flush=True)
            if attempt == 2:
                raise Stop(f"{name}: failed twice ({e})") from e
        except Stop:
            log("part_stop", part=name, attempt=attempt, error=traceback.format_exc()[-800:])
            raise
        except (AssertionError, CommandError, IndexError, ValueError, StopIteration) as e:
            log("part_mismatch", part=name, attempt=attempt, error=traceback.format_exc()[-800:])
            raise Stop(f"{name}: behaviour differs from expectation: {type(e).__name__}: {e}") from e
    return False
