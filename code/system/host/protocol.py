"""The trusted operator: signs commands and checks the authority's receipts.

Attack code receives only the strings this class returns, never a key.
"""
from __future__ import annotations

import hashlib
import hmac
import time

DEVICE_ID = "auth01"
ZERO_NONCE = "0" * 32
PHASES = ("none", "pending", "done", "interrupted")


def hmac_tag(key: bytes, body: str) -> str:
    return hmac.new(key, body.encode("ascii"), hashlib.sha256).hexdigest()


def ecdsa_tag(private: bytes, body: str) -> str:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

    key = ec.derive_private_key(int.from_bytes(private, "big"), ec.SECP256R1())
    r, s = decode_dss_signature(key.sign(body.encode("ascii"), ec.ECDSA(hashes.SHA256())))
    return f"{r:064x}{s:064x}"


class Operator:
    def __init__(self, keys: dict, suite: str = "hmac", first_counter: int | None = None) -> None:
        self._keys = keys
        self.suite = suite
        # Milliseconds since 1970 keeps the counter increasing across runs of the harness.
        self.counter = int(time.time() * 1000) if first_counter is None else first_counter

    def command(self, nonce: str, pulse_ms: int, lo: int, hi: int, device: str = DEVICE_ID) -> tuple[str, str]:
        self.counter += 1
        body = f"C1|{device}|{self.counter}|{nonce}|{pulse_ms}|{lo}|{hi}"
        if self.suite == "ecdsa":
            return body, ecdsa_tag(self._keys["op_priv"], body)
        return body, hmac_tag(self._keys["op_hmac"], body)

    def check_receipt(self, body: str, tag: str, nonce: str) -> dict | None:
        """Return the receipt's contents, or None if it is not a genuine answer to `nonce`."""
        if not hmac.compare_digest(hmac_tag(self._keys["receipt_hmac"], body), tag):
            return None
        fields = body.split("|")
        if len(fields) != 6 or fields[0] != "R1" or fields[1] != DEVICE_ID or fields[2] != nonce:
            return None
        return {"boot": int(fields[3]), "counter": int(fields[4]), "state": PHASES[int(fields[5])]}
