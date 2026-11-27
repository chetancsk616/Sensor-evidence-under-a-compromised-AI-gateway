"""Message construction. `Operator` is the trusted role; gateway attack code only ever
receives the strings it returns, never the key."""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from pathlib import Path

DEVICE_ID = "auth01"
ZERO_NONCE = "0" * 32
KEYFILE = Path(__file__).resolve().parent / "keys_local.json"


def tag(key: bytes, body: str) -> str:
    return hmac.new(key, body.encode("ascii"), hashlib.sha256).hexdigest()


class Operator:
    def __init__(self) -> None:
        self._key = bytes.fromhex(json.loads(KEYFILE.read_text())["op"])
        self._ctr = int(time.time() * 1000)  # keeps increasing across test runs

    def command(self, nonce: str, pulse_ms: int, lo: int, hi: int) -> tuple[str, str]:
        self._ctr += 1
        body = f"C1|{DEVICE_ID}|{self._ctr}|{nonce}|{pulse_ms}|{lo}|{hi}"
        return body, tag(self._key, body)
