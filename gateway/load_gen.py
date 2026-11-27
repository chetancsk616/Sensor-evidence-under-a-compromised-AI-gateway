"""Gateway-side load generator for the pilot (UDP echo + TCP sink on the ESP32).

Windows' built-in `ping` sends about one packet per second and cannot flood,
so ICMP is deliberately not used. Load comes from UDP (port 5001, echoed by the
board, so it exercises RX and TX) and TCP (port 5002, sink).

Standalone:  python load_gen.py --ip 192.168.1.50 --mode mixed --seconds 30
As a module: with LoadGen(ip, "udp", pps=500): ...
"""
from __future__ import annotations

import argparse
import os
import socket
import threading
import time

UDP_PORT = 5001
TCP_PORT = 5002


class LoadGen:
    def __init__(self, ip: str, mode: str, pps: int = 500, size: int = 256,
                 udp_port: int = UDP_PORT, tcp_port: int = TCP_PORT):
        if mode not in ("udp", "tcp", "mixed"):
            raise ValueError("mode must be udp, tcp or mixed")
        self.ip, self.mode, self.pps, self.size = ip, mode, pps, size
        self.udp_port, self.tcp_port = udp_port, tcp_port
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self.stats = {"udp_sent": 0, "udp_recv": 0, "tcp_bytes": 0, "tcp_reconnects": 0}

    # -- workers -----------------------------------------------------------------------
    def _udp(self) -> None:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setblocking(False)
        payload = os.urandom(self.size)
        interval = 1.0 / self.pps if self.pps > 0 else 0.0
        nxt = time.perf_counter()
        while not self._stop.is_set():
            try:
                s.sendto(payload, (self.ip, self.udp_port))
                self.stats["udp_sent"] += 1
            except OSError:
                pass
            try:
                while True:
                    s.recvfrom(2048)
                    self.stats["udp_recv"] += 1
            except OSError:
                pass
            if interval:
                nxt += interval
                delay = nxt - time.perf_counter()
                if delay > 0.001:
                    time.sleep(delay - 0.0005)
                while time.perf_counter() < nxt and not self._stop.is_set():
                    pass
                if delay < -1.0:          # fell far behind; do not burst to catch up
                    nxt = time.perf_counter()
        s.close()

    def _tcp(self) -> None:
        chunk = os.urandom(1024)
        while not self._stop.is_set():
            try:
                s = socket.create_connection((self.ip, self.tcp_port), timeout=3)
                s.settimeout(1.0)
            except OSError:
                self.stats["tcp_reconnects"] += 1
                time.sleep(0.5)
                continue
            try:
                while not self._stop.is_set():
                    s.sendall(chunk)
                    self.stats["tcp_bytes"] += len(chunk)
            except OSError:
                self.stats["tcp_reconnects"] += 1
            finally:
                s.close()

    # -- control -----------------------------------------------------------------------
    def start(self) -> "LoadGen":
        targets = []
        if self.mode in ("udp", "mixed"):
            targets.append(self._udp)
        if self.mode in ("tcp", "mixed"):
            targets.append(self._tcp)
        for t in targets:
            th = threading.Thread(target=t, daemon=True)
            th.start()
            self._threads.append(th)
        return self

    def stop(self) -> dict:
        self._stop.set()
        for th in self._threads:
            th.join(timeout=5)
        return dict(self.stats)

    def __enter__(self) -> "LoadGen":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ip", required=True)
    ap.add_argument("--mode", choices=["udp", "tcp", "mixed"], default="udp")
    ap.add_argument("--pps", type=int, default=500, help="UDP packets/s (0 = as fast as possible)")
    ap.add_argument("--size", type=int, default=256, help="UDP payload bytes (<=512)")
    ap.add_argument("--seconds", type=float, default=30)
    a = ap.parse_args()
    lg = LoadGen(a.ip, a.mode, a.pps, a.size).start()
    try:
        time.sleep(a.seconds)
    finally:
        print(lg.stop())


if __name__ == "__main__":
    main()
