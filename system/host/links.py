"""Line links to the two boards: real ones over USB serial, or the simulator (the same firmware
logic compiled for the PC, see tests/host). Both offer the same methods, so every test runs on both.
"""
from __future__ import annotations

import ctypes
import random
import time
from pathlib import Path

SYSTEM = Path(__file__).resolve().parent.parent
SIM_LIBRARY = SYSTEM / "build-host" / "lib" / "libsim.so"
BAUD = 460800
DAMAGED = b"\xff" * 8  # no genuine reply contains a byte outside ASCII


class BoardError(Exception):
    """The link failed or the board did not answer: the trial says nothing about the protocol."""


class CommandError(Exception):
    """The board answered #ERR."""


def finish(command: str, lines: list[str]) -> list[str]:
    if lines and lines[-1].startswith("#ERR"):
        raise CommandError(f"{command.split()[0]}: {lines[-1]}")
    return lines


# --------------------------------------------------------------------------- real hardware
class SerialLink:
    """A serial port that survives the board or the cable disappearing for a while."""

    def __init__(self, port: str, baud: int = BAUD, serial_module=None) -> None:
        if serial_module is None:
            import serial as serial_module
        self._serial = serial_module
        self.port, self.baud = port, baud
        self.ser = None
        self.reconnects = 0
        self.open()

    def open(self) -> None:
        s = self._serial.Serial()
        s.port, s.baudrate, s.timeout, s.write_timeout = self.port, self.baud, 0.2, 5
        s.dtr = False  # keep DTR/RTS released so opening the port does not reset the board
        s.rts = False
        try:
            s.open()
        except (OSError, ValueError) as e:
            raise BoardError(f"{self.port}: cannot open: {e}") from e
        self.ser = s

    def close(self) -> None:
        if self.ser is not None:
            try:
                self.ser.close()
            except OSError:
                pass
            self.ser = None

    def reconnect(self, patience: float = 120.0, wait: float = 2.0) -> None:
        self.close()
        deadline = time.monotonic() + patience
        while True:
            try:
                self.open()
                self.reconnects += 1
                return
            except BoardError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(wait)

    def _guard(self, action):
        """Run a port operation, turning every driver failure into BoardError."""
        if self.ser is None:
            raise BoardError(f"{self.port}: port is closed")
        try:
            return action(self.ser)
        except OSError as e:  # SerialException derives from OSError
            self.close()
            raise BoardError(f"{self.port}: {e}") from e

    def _read_until(self, done, timeout: float, intact: bool = False) -> list[str]:
        """Read lines until done(line). With intact, a run of 0xFF bytes ends the wait at once:
        the bridge has delivered a damaged packet and the reply it replaced will not come.
        Not used while waiting for a reboot, where the boot loader's output looks like noise."""
        deadline = time.monotonic() + timeout
        lines: list[str] = []
        while time.monotonic() < deadline:
            raw = self._guard(lambda s: s.readline())
            if not raw:
                continue
            if intact and DAMAGED in raw:
                raise BoardError(f"{self.port}: damaged bytes on the link ({raw.count(0xFF)} of value 0xFF)")
            line = raw.decode("ascii", errors="ignore").strip()
            lines.append(line)
            if done(line):
                return lines
        raise BoardError(f"{self.port}: no answer within {timeout:g} s; last lines {lines[-3:]}")

    def _write(self, text: str) -> None:
        def go(s):
            s.reset_input_buffer()
            s.write((text + "\n").encode("ascii"))
            s.flush()
        self._guard(go)

    def cmd(self, text: str, timeout: float = 15.0) -> list[str]:
        self._write(text)
        return finish(text, self._read_until(lambda l: l.startswith(("#OK", "#ERR")), timeout, intact=True))

    def hard_reset(self, timeout: float = 12.0) -> None:
        """Pulse EN through RTS, the sequence esptool uses."""
        def pulse(s):
            s.dtr = False
            s.rts = True
            time.sleep(0.1)
            s.reset_input_buffer()
            s.rts = False
        self._guard(pulse)
        self._read_until(lambda l: l.startswith("BOOT,"), timeout)

    def restart(self, timeout: float = 12.0) -> None:
        self.cmd("restart")
        self._read_until(lambda l: l.startswith("BOOT,"), timeout)

    def request_with_reset(self, line: str, rng: random.Random, max_delay_us: int) -> dict:
        """Arm the board's own timer, send the request, wait for the reboot it causes."""
        delay = rng.randint(1, max_delay_us)
        self.cmd(f"resetat {delay}")
        self._write(line)
        before = self._read_until(lambda l: l.startswith("BOOT,"), 12.0)
        reply = next((l for l in before if l.startswith("RES,")), None)
        return {"delay_us": delay, "reply_before_reset": reply}


class WallClock:
    simulated = False

    def now(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        if seconds > 0:
            time.sleep(seconds)


# --------------------------------------------------------------------------- simulator
class SimWorld:
    """Both simulated boards and the wires between them."""

    simulated = True

    def __init__(self, keys: dict, library: Path = SIM_LIBRARY) -> None:
        lib = ctypes.CDLL(str(library))
        p = ctypes.c_void_p
        for name, res, args in (
            ("simlib_new", p, []), ("simlib_free", None, [p]), ("simlib_size", ctypes.c_size_t, []),
            ("simlib_save", None, [p, p]), ("simlib_load", None, [p, p]),
            ("simlib_set_keys", None, [p] + [ctypes.c_char_p] * 6),
            ("simlib_authority", ctypes.c_char_p, [p, ctypes.c_char_p]),
            ("simlib_sensor", ctypes.c_char_p, [p, ctypes.c_char_p]),
            ("simlib_advance", None, [p, ctypes.c_int64]), ("simlib_reset_authority", None, [p]),
            ("simlib_reset_sensor", None, [p]), ("simlib_set_phys", None, [p, ctypes.c_int]),
            ("simlib_set_crash", None, [p, ctypes.c_int]), ("simlib_crashed", ctypes.c_int, [p]),
            ("simlib_now", ctypes.c_int64, [p]), ("simlib_crash_stage", ctypes.c_int, [p]),
            ("simlib_observe", ctypes.c_int, [p, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int64),
                                              ctypes.c_int, ctypes.POINTER(ctypes.c_int)]),
            ("simlib_state", None, [p, ctypes.POINTER(ctypes.c_uint64), ctypes.c_char_p]),
        ):
            f = getattr(lib, name)
            f.restype, f.argtypes = res, args
        self.lib = lib
        self.h = lib.simlib_new()
        self._size = lib.simlib_size()
        lib.simlib_set_keys(self.h, keys["op_hmac"], keys["ev_hmac"], keys["receipt_hmac"], keys["op_pub"],
                            keys["ev_pub"], keys["ev_priv"])
        self.authority = SimAuthority(self)
        self.sensor = SimSensor(self)

    def close(self) -> None:
        if self.h:
            self.lib.simlib_free(self.h)
            self.h = None

    def save(self) -> bytes:
        buf = ctypes.create_string_buffer(self._size)
        self.lib.simlib_save(self.h, buf)
        return buf.raw

    def load(self, snapshot: bytes) -> None:
        self.lib.simlib_load(self.h, snapshot)

    def now(self) -> float:
        return self.lib.simlib_now(self.h) / 1e6

    def sleep(self, seconds: float) -> None:
        if seconds > 0:
            self.lib.simlib_advance(self.h, int(round(seconds * 1e6)))

    def state(self) -> tuple[list[int], str]:
        out = (ctypes.c_uint64 * 8)()
        nonce = ctypes.create_string_buffer(33)
        self.lib.simlib_state(self.h, out, nonce)
        return list(out), nonce.value.decode()


class SimAuthority:
    reconnects = 0

    def __init__(self, world: SimWorld) -> None:
        self.w = world

    def cmd(self, text: str, timeout: float = 0) -> list[str]:
        if text == "restart":
            self.restart()
            return ["#OK"]
        if text == "sys":
            return ["INFO,platform,simulator", "#OK"]
        out = self.w.lib.simlib_authority(self.w.h, text.encode("ascii")).decode("ascii")
        return finish(text, out.splitlines())

    def restart(self) -> None:
        self.w.lib.simlib_reset_authority(self.w.h)

    hard_reset = restart

    def reconnect(self) -> None:
        pass

    def request_with_reset(self, line: str, rng: random.Random, max_delay_us: int) -> dict:
        """Cut execution at a random crash opportunity; past the last one, reset during the pulse."""
        k = rng.randrange(16)
        self.w.lib.simlib_set_crash(self.w.h, k)
        lines = self.cmd(line)
        info = {"crash_point": k, "reply_before_reset": next((l for l in lines if l.startswith("RES,")), None)}
        if not self.w.lib.simlib_crashed(self.w.h):
            self.w.sleep(rng.uniform(0, 0.06))
            self.w.lib.simlib_set_crash(self.w.h, -1)
            self.restart()
        return info


class SimSensor:
    reconnects = 0
    LSB_PER_STEP = 15.15  # DAC setting to ADC counts, matching the wired boards approximately

    def __init__(self, world: SimWorld) -> None:
        self.w = world

    def cmd(self, text: str, timeout: float = 0) -> list[str]:
        word, _, rest = text.partition(" ")
        if word == "stim":
            self.w.lib.simlib_set_phys(self.w.h, min(4095, round(int(rest) * self.LSB_PER_STEP)))
            return ["#OK"]
        if text == "obs":
            level, n = ctypes.c_int(), ctypes.c_int()
            widths = (ctypes.c_int64 * 64)()
            rises = self.w.lib.simlib_observe(self.w.h, ctypes.byref(level), widths, 64, ctypes.byref(n))
            joined = ";".join(str(widths[i]) for i in range(n.value))
            return [f"OBS,count,{rises}", f"OBS,level,{level.value}", f"OBS,widths,{joined}", "#OK"]
        if text == "sys":
            return ["INFO,platform,simulator", "#OK"]
        if text == "restart":
            self.restart()
            return ["#OK"]
        out = self.w.lib.simlib_sensor(self.w.h, text.encode("ascii")).decode("ascii")
        return finish(text, out.splitlines())

    def restart(self) -> None:
        self.w.lib.simlib_reset_sensor(self.w.h)

    hard_reset = restart

    def reconnect(self) -> None:
        pass
