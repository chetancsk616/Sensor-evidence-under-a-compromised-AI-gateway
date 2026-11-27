"""Shared helpers for talking to the pilot firmware over the serial console."""
from __future__ import annotations

import datetime
import hashlib
import pathlib
import time
from typing import Callable, List

import serial

DEFAULT_BAUD = 460800
ROOT = pathlib.Path(__file__).resolve().parent.parent


def now_iso() -> str:
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Board:
    """Line-oriented client for the firmware command shell."""

    def __init__(self, port: str, baud: int = DEFAULT_BAUD):
        self.port = port
        self.ser = serial.Serial()
        self.ser.port = port
        self.ser.baudrate = baud
        self.ser.timeout = 0.2
        # Keep DTR/RTS de-asserted at open so opening the port does not reset the board
        # (some USB-UART bridges still pulse them; callers that care use hard_reset()).
        self.ser.dtr = False
        self.ser.rts = False
        self.ser.open()

    def close(self) -> None:
        self.ser.close()

    def __enter__(self) -> "Board":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # -- low level -----------------------------------------------------------------
    def _readline(self) -> str | None:
        raw = self.ser.readline()
        if not raw:
            return None
        return raw.decode("ascii", errors="ignore").strip()

    def read_until(self, pred: Callable[[str], bool], timeout: float) -> List[str]:
        deadline = time.monotonic() + timeout
        lines: List[str] = []
        while time.monotonic() < deadline:
            line = self._readline()
            if line is None:
                continue
            lines.append(line)
            if pred(line):
                return lines
        raise TimeoutError(f"timed out after {timeout:.0f}s; last lines: {lines[-5:]}")

    # -- commands --------------------------------------------------------------------
    def hard_reset(self, timeout: float = 10.0) -> List[str]:
        """Pulse EN via RTS (same sequence esptool uses) and return the boot lines."""
        self.ser.dtr = False
        self.ser.rts = True
        time.sleep(0.1)
        self.ser.reset_input_buffer()
        self.ser.rts = False
        return self.read_until(lambda l: l.startswith("BOOT,ready"), timeout)

    def cmd(self, text: str, timeout: float = 15.0) -> List[str]:
        """Send one command; return all lines up to and including #OK. Raises on #ERR."""
        self.ser.reset_input_buffer()
        self.ser.write((text + "\n").encode("ascii"))
        self.ser.flush()
        lines = self.read_until(lambda l: l.startswith("#OK") or l.startswith("#ERR"), timeout)
        if lines[-1].startswith("#ERR"):
            raise RuntimeError(f"firmware error for '{text.split()[0]}': {lines[-1]}")
        return lines


def kv_lines(lines: List[str], prefix: str) -> dict:
    """Parse 'PREFIX,key,value' lines into a dict."""
    out = {}
    for l in lines:
        if l.startswith(prefix + ","):
            parts = l.split(",", 2)
            if len(parts) == 3:
                out[parts[1]] = parts[2]
    return out
