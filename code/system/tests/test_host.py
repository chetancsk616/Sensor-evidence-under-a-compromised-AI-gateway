"""Module tests for the laptop-side tools. No boards needed.

    python -m unittest discover -s system/tests -p "test_*.py"
"""
from __future__ import annotations

import hashlib
import hmac
import json
import random
import sys
import tempfile
import time
import unittest
from pathlib import Path

HOST = Path(__file__).resolve().parent.parent / "host"
sys.path.insert(0, str(HOST))

import analyze  # noqa: E402
import keys as keymod  # noqa: E402
import links  # noqa: E402
import run  # noqa: E402
import scenarios as S  # noqa: E402
from protocol import Operator, ecdsa_tag, hmac_tag  # noqa: E402
from rig import Config, Rig  # noqa: E402

KEYS = {k: bytes.fromhex(v) for k, v in keymod.new_keys().items()}


class ProtocolTests(unittest.TestCase):
    def test_command_format_and_counter(self):
        op = Operator(KEYS, first_counter=10)
        body, tag = op.command("0" * 32, 50, 2000, 4095)
        self.assertEqual(body, "C1|auth01|11|" + "0" * 32 + "|50|2000|4095")
        self.assertEqual(tag, hmac.new(KEYS["op_hmac"], body.encode(), hashlib.sha256).hexdigest())
        self.assertIn("|12|", op.command("0" * 32, 50, 2000, 4095)[0])

    def test_ecdsa_tag_verifies_with_public_key(self):
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

        tag = ecdsa_tag(KEYS["op_priv"], "hello")
        self.assertEqual(len(tag), 128)
        public = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), KEYS["op_pub"])
        public.verify(encode_dss_signature(int(tag[:64], 16), int(tag[64:], 16)), b"hello", ec.ECDSA(hashes.SHA256()))

    def test_receipt_checks(self):
        op = Operator(KEYS)
        nonce = "ab" * 16
        body = f"R1|auth01|{nonce}|3|42|2"
        tag = hmac_tag(KEYS["receipt_hmac"], body)
        self.assertEqual(op.check_receipt(body, tag, nonce), {"boot": 3, "counter": 42, "state": "done"})
        self.assertIsNone(op.check_receipt(body.replace("|2", "|3"), tag, nonce))
        self.assertIsNone(op.check_receipt(body, tag, "cd" * 16))
        self.assertIsNone(op.check_receipt(body, hmac_tag(KEYS["op_hmac"], body), nonce))

    def test_key_headers_separate_roles(self):
        keys = {k: v.hex() for k, v in KEYS.items()}
        self.assertEqual(len(bytes.fromhex(keys["op_pub"])), 65)
        header = keymod.header(KEYS, {"K_EV_HMAC": "ev_hmac"})
        self.assertIn("K_EV_HMAC[32]", header)
        self.assertNotIn(", ".join(f"0x{b:02x}" for b in KEYS["op_hmac"]), header)


class FakePort:
    """Stands in for pyserial: scripted replies, and failures on demand."""

    def __init__(self, module):
        self.module = module
        self.queue: list[bytes] = []
        self.written = b""

    def open(self):
        if self.module.open_failures:
            self.module.open_failures -= 1
            raise OSError("port missing")

    def close(self):
        pass

    def reset_input_buffer(self):
        pass

    def write(self, data):
        if self.module.write_failures:
            self.module.write_failures -= 1
            raise PermissionError(13, "The device does not recognize the command")
        self.written += data
        self.queue += self.module.replies.pop(0) if self.module.replies else []

    def flush(self):
        pass

    def readline(self):
        return self.queue.pop(0) if self.queue else b""


class FakeSerial:
    def __init__(self):
        self.open_failures = self.write_failures = 0
        self.replies: list[list[bytes]] = []

    def Serial(self):  # noqa: N802 (mimics pyserial)
        return FakePort(self)


class SerialLinkTests(unittest.TestCase):
    def test_reply_and_error(self):
        fake = FakeSerial()
        fake.replies = [[b"INFO,a,1\n", b"#OK\n"], [b"#ERR,bad\n"]]
        link = links.SerialLink("X", serial_module=fake)
        self.assertEqual(link.cmd("info"), ["INFO,a,1", "#OK"])
        with self.assertRaises(links.CommandError):
            link.cmd("nonsense")

    def test_driver_failure_becomes_board_error_and_reconnects(self):
        # The failure that ended the earlier full run: the driver raising in the middle of a write.
        fake = FakeSerial()
        link = links.SerialLink("X", serial_module=fake)
        fake.write_failures = 1
        with self.assertRaises(links.BoardError):
            link.cmd("info")
        with self.assertRaises(links.BoardError):
            link.cmd("info")  # closed until reconnected
        fake.open_failures = 2
        link.reconnect(patience=5, wait=0.01)
        fake.replies = [[b"#OK\n"]]
        self.assertEqual(link.cmd("info"), ["#OK"])
        self.assertEqual(link.reconnects, 1)

    def test_gives_up_when_port_stays_missing(self):
        fake = FakeSerial()
        link = links.SerialLink("X", serial_module=fake)
        fake.open_failures = 10_000
        with self.assertRaises(links.BoardError):
            link.reconnect(patience=0.05, wait=0.01)

    def test_damaged_reply_fails_at_once(self):
        fake = FakeSerial()
        fake.replies = [[b"\xff" * 64 + b"\r\n"]]
        link = links.SerialLink("X", serial_module=fake)
        start = time.monotonic()
        with self.assertRaisesRegex(links.BoardError, "damaged"):
            link.cmd("info", timeout=30)
        self.assertLess(time.monotonic() - start, 5)

    def test_noise_while_waiting_for_a_reboot_is_ignored(self):
        fake = FakeSerial()
        fake.replies = [[b"#OK\n", b"\xff" * 20 + b"\n", b"BOOT,ready\n"]]
        links.SerialLink("X", serial_module=fake).restart(timeout=5)

    def test_silence_times_out(self):
        link = links.SerialLink("X", serial_module=FakeSerial())
        with self.assertRaises(links.BoardError):
            link.cmd("info", timeout=0.05)


class ScenarioTests(unittest.TestCase):
    def test_matrix_size_and_expectations(self):
        cells = S.matrix_cells()
        self.assertEqual(len(cells), 15 * 12 + 4)
        for t, a, f in cells:
            self.assertIsInstance(S.matrix_expected(t, a, f), bool)
        self.assertTrue(S.matrix_expected("stockpiled_evidence", "C", 2))
        self.assertFalse(S.matrix_expected("stockpiled_evidence", "C", 3))
        with self.assertRaises(ValueError):
            S.matrix_expected("unknown", "C", 3)

    def test_mutations_change_the_line(self):
        rng = random.Random(1)
        line = "req C1|a|1 abcdef"
        self.assertGreater(sum(S.mutate(line, rng)[0] != line for _ in range(200)), 190)

    def test_junk_never_contains_instrumentation(self):
        rng = random.Random(2)
        for _ in range(500):
            line = S.junk_line(None, rng)
            self.assertNotIn("\n", line)
            self.assertTrue(line)


class FlakyRig:
    """A rig whose trials fail a set number of times, to test the runner's recovery."""

    def __init__(self, failures: int):
        self.failures, self.recoveries, self.config = failures, 0, Config()

    def apply(self, config=None):
        pass

    clear = settle = apply

    class clock:
        @staticmethod
        def sleep(seconds):
            pass

    def observe(self):
        return {"count": 1}

    def stim(self, value):
        pass

    def recover(self):
        self.recoveries += 1


class RecoveryTests(unittest.TestCase):
    def test_recovery_restores_the_source_level(self):
        # What ended a hardware run: the restarted sensor board came back with its source at zero.
        sent = []

        class Link:
            def __init__(self, name):
                self.name = name

            def cmd(self, text, timeout=0):
                sent.append((self.name, text))
                return ["#OK"]

            def reconnect(self):
                pass

            def hard_reset(self):
                sent.append((self.name, "hard reset"))

        class Clock:
            def now(self):
                return 0.0

            def sleep(self, seconds):
                pass

        rig = Rig(Link("auth"), Link("sensor"), Clock(), operator=type("O", (), {})())
        rig.stim(200)
        del sent[:]
        rig.recover()
        self.assertIn(("sensor", "stim 200"), sent)
        self.assertGreater(sent.index(("sensor", "stim 200")), sent.index(("sensor", "hard reset")))


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.original = run.run_one
        self.dir = tempfile.TemporaryDirectory()
        self.out = Path(self.dir.name)
        self.groups = run.plan(["receipts"], {"receipts": 4}, "hmac")

        def fake_run_one(rig, g, i, rng, cache):
            if rig.failures:
                rig.failures -= 1
                raise links.BoardError("port gone")
            return {"ok": True}
        run.run_one = fake_run_one

    def tearDown(self):
        run.run_one = self.original
        self.dir.cleanup()

    def test_link_failure_is_retried_not_fatal(self):
        rig = FlakyRig(failures=2)
        totals = run.execute(rig, self.groups, self.out, seed=1, log=lambda m: None)
        self.assertEqual(totals["valid"], 20)
        self.assertEqual(totals["invalid"], 2)
        self.assertEqual(rig.recoveries, 2)
        lines = (self.out / "trials.jsonl").read_text(encoding="utf-8").splitlines()
        failed = [r for r in map(json.loads, lines) if "invalid" in r]
        self.assertEqual([r["pulses_seen_at_failure"] for r in failed], [1, 1])

    def test_abort_after_too_many_failures_then_resume(self):
        with self.assertRaises(SystemExit):
            run.execute(FlakyRig(failures=10_000), self.groups, self.out, seed=1, log=lambda m: None)
        trials = self.out / "trials.jsonl"
        trials.write_text(trials.read_text() + '{"cut off by a pow', encoding="utf-8")
        totals = run.execute(FlakyRig(failures=0), self.groups, self.out, seed=1, log=lambda m: None)
        self.assertEqual(totals["valid"], 20)
        self.assertEqual(sum(run.completed(trials).values()), 20)
        totals = run.execute(FlakyRig(failures=0), self.groups, self.out, seed=1, log=lambda m: None)
        self.assertEqual(totals, {})  # nothing left to do

    def test_plan_covers_every_phase(self):
        counts = {p: 10 for p in run.PHASES}
        groups = run.plan(list(run.PHASES), counts, "hmac")
        self.assertEqual({g["phase"] for g in groups}, set(run.PHASES))
        self.assertEqual(len({g["key"] for g in groups}), len(groups), "group keys must be unique")


class AnalyzeTests(unittest.TestCase):
    def test_wilson_bound(self):
        self.assertAlmostEqual(analyze.wilson_upper(0, 30), 0.1135, places=3)
        self.assertAlmostEqual(analyze.wilson_upper(0, 3000), 0.00128, places=4)
        self.assertEqual(analyze.wilson_upper(0, 0), 1.0)
        self.assertEqual(analyze.wilson_upper(5, 5), 1.0)

    def test_quantiles(self):
        d = analyze.describe(list(range(1, 101)))
        self.assertEqual((d["median"], d["p95"], d["p99"], d["max"]), (50.5, 95, 99, 100))

    def test_matrix_summary_flags_unexpected_and_uses_latest_record(self):
        def rec(i, pulses, expected):
            return {"key": "k", "i": i, "phase": "matrix", "name": "legit", "arch": "C", "fresh": 3, "suite": "hmac",
                    "pulses": pulses, "expected": expected,
                    "reply": {"decision": "ACCEPT" if pulses else "REJECT", "reason": "OK"}}
        with tempfile.TemporaryDirectory() as d:
            run_dir = Path(d)
            lines = [rec(0, 0, True), rec(0, 1, True), rec(1, 0, True), {"key": "k", "i": 2, "invalid": "x"}]
            (run_dir / "trials.jsonl").write_text("\n".join(json.dumps(r) for r in lines) + "\n")
            (run_dir / "manifest.json").write_text('{"simulated": true}')
            s = analyze.summarise(run_dir)
            self.assertEqual((s["valid"], s["invalid"]), (2, 1))
            self.assertEqual((s["matrix"][0]["acted"], s["matrix"][0]["unexpected"]), (1, 1))
            self.assertIn("1/2 FAIL", analyze.markdown(s))


if __name__ == "__main__":
    unittest.main()
