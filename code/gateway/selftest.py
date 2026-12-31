"""Offline self-test: no board needed.

1. Builds a synthetic batch (known effects) and checks analyze.py flags exactly what it should.
2. Runs load_gen against local UDP-echo and TCP-sink servers and checks traffic flows.

  python selftest.py
"""
from __future__ import annotations

import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def write_run(path: Path, cond: str, rng: np.random.Generator, *, jitter: float, fail: float,
              noise: float, late_prob: float = 0.0) -> None:
    n, rate = 30_000, 1000
    d = np.full(n, 1000.0) + rng.normal(0, jitter, n)
    d[rng.random(n) < late_prob] += 4000                                # occasional late sample
    d = np.clip(d, 1, 65535).astype(int)
    d[0] = 0
    raw = np.clip(rng.normal(2048, noise, n), 0, 4095).astype(int)
    status = (rng.random(n) < fail).astype(int)
    with path.open("w") as f:
        f.write(f"# condition={cond}\n# adc=adc1\n# rate={rate}\n# seconds=30\n")
        f.write("delta_us,raw,status\n")
        for a, b, c in zip(d, raw, status):
            f.write(f"{a},{b},{c}\n")


def test_analyze() -> None:
    rng = np.random.default_rng(0)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        specs = {                       # condition -> (jitter, fail, noise, late_prob)
            "wifi_idle": (5, 0.0, 1.0, 0.0),
            "same_as_idle": (5, 0.0, 1.0, 0.0),
            "timing_hit": (200, 0.0, 1.0, 0.01),
            "rare_late_hit": (5, 0.0, 1.0, 0.002),     # invisible at p99, visible at p99.9
            "fail_hit": (5, 0.002, 1.0, 0.0),
            "noise_hit": (5, 0.0, 4.0, 0.0),
        }
        for cond, (j, f, nz, lp) in specs.items():
            for i in range(12):
                write_run(td / f"{cond}__{i:03d}.csv", cond, rng, jitter=j, fail=f, noise=nz, late_prob=lp)
        out = subprocess.run([sys.executable, str(HERE / "analyze.py"), str(td)],
                             capture_output=True, text=True, check=True).stdout
        flags = {l.split("**")[1]: l for l in out.splitlines() if l.startswith("- **")}
        assert "no flag" in flags["same_as_idle"], flags["same_as_idle"]
        assert "P1" in flags["timing_hit"], flags["timing_hit"]
        assert "P1" in flags["rare_late_hit"], flags["rare_late_hit"]
        assert "P2" in flags["fail_hit"], flags["fail_hit"]
        assert "P3" in flags["noise_hit"], flags["noise_hit"]
        assert "P1" not in flags["noise_hit"] and "P2" not in flags["noise_hit"], flags["noise_hit"]
    print("analyze.py: OK (flags match the synthetic effects)")


def test_load_gen() -> None:
    sys.path.insert(0, str(HERE))
    from load_gen import LoadGen

    stop = threading.Event()
    got = {"udp": 0, "tcp": 0}

    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.bind(("127.0.0.1", 0))
    udp.settimeout(0.2)
    tcp = socket.socket()
    tcp.bind(("127.0.0.1", 0))
    tcp.listen(1)
    tcp.settimeout(0.2)

    def udp_srv() -> None:
        while not stop.is_set():
            try:
                data, addr = udp.recvfrom(2048)
                got["udp"] += 1
                udp.sendto(data, addr)
            except OSError:
                pass

    def tcp_srv() -> None:
        while not stop.is_set():
            try:
                c, _ = tcp.accept()
            except OSError:
                continue
            c.settimeout(0.5)
            try:
                while not stop.is_set():
                    b = c.recv(4096)
                    if not b:
                        break
                    got["tcp"] += len(b)
            except OSError:
                pass
            c.close()

    for t in (udp_srv, tcp_srv):
        threading.Thread(target=t, daemon=True).start()

    lg = LoadGen("127.0.0.1", "mixed", pps=200, size=128,
                 udp_port=udp.getsockname()[1], tcp_port=tcp.getsockname()[1])
    lg.start()
    time.sleep(2.0)
    stats = lg.stop()
    stop.set()
    assert got["udp"] > 100, got
    assert stats["udp_recv"] > 50, stats
    assert got["tcp"] > 10_000, got
    print(f"load_gen.py: OK (udp sent {stats['udp_sent']}, echoed {stats['udp_recv']}, tcp bytes {got['tcp']})")


if __name__ == "__main__":
    test_analyze()
    test_load_gen()
    print("selftest passed")
