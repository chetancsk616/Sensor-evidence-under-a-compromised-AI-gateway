"""E1/E2 runner: ADC sampling on the authority board under different gateway conditions.

Conditions are run in randomized order, one sampling run each, repeated --runs times.
Each run is saved as a CSV (with '# key=value' header lines) plus one manifest.json for
the whole batch. Wi-Fi credentials are never written to disk.

Example (ADC1, the real experiment):
  python run_batch.py --port COM6 --esp-ip 192.168.1.50 --ssid MyAP --adc adc1 \
      --rate 1000 --seconds 30 --runs 30 --core 1 --prio 5 --warmup 300

Example (ADC2 positive control):
  python run_batch.py --port COM6 --esp-ip 192.168.1.50 --ssid MyAP --adc adc2 ...
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import random
import socket
import sys
import time
from pathlib import Path

from load_gen import UDP_PORT, LoadGen
from pilot_common import ROOT, Board, kv_lines, now_iso, sha256_file

# name -> (radio on?, load mode or None)
CONDITIONS = {
    "wifi_off": (False, None),
    "wifi_idle": (True, None),
    "udp_load": (True, "udp"),
    "tcp_load": (True, "tcp"),
    "mixed_load": (True, "mixed"),
}


def set_radio(board: Board, want: bool, state: dict, ssid: str, pw: str) -> None:
    if want and not state["on"]:
        cmd = f'wifi on "{ssid}"' + (f' "{pw}"' if pw else "")
        board.cmd(cmd, timeout=40)
        state["on"] = True
    elif not want and state["on"]:
        board.cmd("wifi off")
        state["on"] = False


# Run-validity criteria (see PREREG.md amendments). A run that fails them is not data.
MIN_UDP_ECHOED = 5000          # packets echoed back by the board during the run
MIN_TCP_BYTES = 1_000_000      # bytes accepted by the board during the run
MAX_CONSECUTIVE_INVALID = 5    # abort the batch: something outside the experiment broke
MAX_ATTEMPTS = 3               # per scheduled run


def link_ok(ip: str, port: int = UDP_PORT) -> bool:
    """True if the board echoes a UDP probe. Called outside the sampling window only."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sk:
        sk.settimeout(0.5)
        for _ in range(6):
            try:
                sk.sendto(b"probe", (ip, port))
                if sk.recvfrom(64)[0] == b"probe":
                    return True
            except OSError:
                time.sleep(0.2)
    return False


def invalid_reason(cond: str, rec: dict) -> str:
    """Empty string if the run met its condition, otherwise why not."""
    radio, load_mode = CONDITIONS[cond]
    want = "1" if radio else "0"
    for k in ("radio_before", "radio_after"):
        if rec.get(k) != want:
            return f"{k}={rec.get(k)} expected {want}"
    if radio and not (rec.get("link_before") and rec.get("link_after")):
        return "board not reachable from the laptop before or after the run"
    st = rec.get("load_stats", {})
    if load_mode in ("udp", "mixed") and st.get("udp_recv", 0) < MIN_UDP_ECHOED:
        return f"udp echoed {st.get('udp_recv', 0)} < {MIN_UDP_ECHOED}"
    if load_mode in ("tcp", "mixed") and st.get("tcp_bytes", 0) < MIN_TCP_BYTES:
        return f"tcp bytes {st.get('tcp_bytes', 0)} < {MIN_TCP_BYTES}"
    return ""


def parse_sample(lines: list[str]) -> tuple[dict, list[str], str]:
    meta, rows, end = {}, [], ""
    for l in lines:
        if l.startswith("#BEGIN,"):
            for kv in l[len("#BEGIN,"):].split(","):
                if "=" in kv:
                    k, v = kv.split("=", 1)
                    meta[k] = v
        elif l.startswith("S,"):
            rows.append(l[2:])
        elif l.startswith("#END"):
            end = l
    return meta, rows, end


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", required=True)
    ap.add_argument("--esp-ip", help="board IP (needed for load conditions)")
    ap.add_argument("--ssid", help="Wi-Fi SSID (needed for any radio-on condition)")
    ap.add_argument("--password", default=os.environ.get("PILOT_WIFI_PASS", ""),
                    help="Wi-Fi password (or set PILOT_WIFI_PASS)")
    ap.add_argument("--adc", choices=["adc1", "adc2"], default="adc1")
    ap.add_argument("--rate", type=int, default=1000)
    ap.add_argument("--seconds", type=int, default=30)
    ap.add_argument("--runs", type=int, default=30, help="runs per condition")
    ap.add_argument("--core", type=int, choices=[0, 1], default=1)
    ap.add_argument("--prio", type=int, default=5)
    ap.add_argument("--conditions", default="wifi_off,wifi_idle,udp_load,tcp_load")
    ap.add_argument("--pps", type=int, default=500, help="UDP packets/s for udp/mixed load")
    ap.add_argument("--size", type=int, default=256, help="UDP payload bytes")
    ap.add_argument("--settle", type=float, default=3.0, help="seconds to wait after changing condition")
    ap.add_argument("--warmup", type=int, default=300, help="idle warm-up seconds before the first run")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default=str(ROOT / "runs"))
    ap.add_argument("--batch", default=time.strftime("%Y%m%d-%H%M%S"))
    a = ap.parse_args()

    conds = [c.strip() for c in a.conditions.split(",") if c.strip()]
    for c in conds:
        if c not in CONDITIONS:
            sys.exit(f"unknown condition '{c}'; choose from {list(CONDITIONS)}")
    needs_radio = any(CONDITIONS[c][0] for c in conds)
    needs_load = any(CONDITIONS[c][1] for c in conds)
    if needs_radio and not a.ssid:
        sys.exit("--ssid is required for radio-on conditions")
    if needs_load and not a.esp_ip:
        sys.exit("--esp-ip is required for load conditions")

    outdir = Path(a.out) / a.batch
    outdir.mkdir(parents=True, exist_ok=True)
    prereg = ROOT / "PREREG.md"

    manifest = {
        "batch": a.batch,
        "started": now_iso(),
        "args": {k: v for k, v in vars(a).items() if k != "password"},
        "prereg_sha256": sha256_file(prereg) if prereg.exists() else None,
        "host": {"platform": platform.platform(), "python": platform.python_version()},
        "runs": [],
    }

    def save_manifest() -> None:
        (outdir / "manifest.json").write_text(json.dumps(manifest, indent=2))

    schedule = [(c, i) for c in conds for i in range(a.runs)]
    random.Random(a.seed).shuffle(schedule)
    print(f"batch {a.batch}: {len(schedule)} runs, order randomized (seed {a.seed})")

    with Board(a.port) as board:
        board.hard_reset()
        manifest["firmware_info"] = kv_lines(board.cmd("info"), "INFO")
        print("firmware:", manifest["firmware_info"])
        state = {"on": False}

        def board_status() -> dict:
            return kv_lines(board.cmd("wifi status"), "NET")

        if needs_radio:
            # Pre-flight: refuse to start if the laptop cannot reach the board. The IP comes from
            # the board itself, so a changed DHCP lease cannot silently break the load conditions.
            set_radio(board, True, state, a.ssid, a.password)
            time.sleep(a.settle)
            ip = board_status().get("ip")
            if not ip or not link_ok(ip):
                sys.exit(f"pre-flight failed: laptop cannot reach the board at {ip}. Same network?")
            a.esp_ip = ip
            manifest["esp_ip"] = ip
            if a.warmup > 0:
                print(f"warm-up {a.warmup}s with radio on ...")
                time.sleep(a.warmup)

        queue = [(c, i, 1) for c, i in schedule]
        bad_in_a_row, n = 0, 0
        while queue:
            cond, idx, attempt = queue.pop(0)
            n += 1
            radio, load_mode = CONDITIONS[cond]
            label = f"{cond}_{idx:03d}"
            rec = {"label": label, "condition": cond, "index": idx, "order": n, "attempt": attempt}
            reason = ""
            try:
                # Trust the board, not our own flag: it may have reset or dropped the radio.
                state["on"] = board_status().get("radio_on") == "1"
                set_radio(board, radio, state, a.ssid or "", a.password)
                time.sleep(a.settle)
                rec["net_before"] = board_status()
                rec["radio_before"] = rec["net_before"].get("radio_on")
                if radio:
                    a.esp_ip = rec["net_before"].get("ip", a.esp_ip)
                    rec["link_before"] = link_ok(a.esp_ip)
                lg = LoadGen(a.esp_ip, load_mode, a.pps, a.size).start() if load_mode else None
                if lg:
                    time.sleep(1.0)
                t0 = time.time()
                try:
                    lines = board.cmd(
                        f"sample {a.adc} {a.rate} {a.seconds} {a.core} {a.prio} {label}",
                        timeout=a.seconds + a.rate * a.seconds / 30000 + 40,
                    )
                finally:
                    if lg:
                        rec["load_stats"] = lg.stop()
                rec["wall_s"] = round(time.time() - t0, 2)
                rec["net_after"] = board_status()
                rec["radio_after"] = rec["net_after"].get("radio_on")
                if radio:
                    time.sleep(1.0)
                    rec["link_after"] = link_ok(a.esp_ip)

                meta, rows, end = parse_sample(lines)
                if len(rows) != a.rate * a.seconds:
                    raise RuntimeError(f"expected {a.rate * a.seconds} sample rows, got {len(rows)}")
                reason = invalid_reason(cond, rec)
            except Exception as e:  # recorded in the manifest; the run is retried
                rec["error"] = repr(e)
                reason = repr(e)

            if reason:
                rec["invalid"] = reason
                bad_in_a_row += 1
                print(f"[{n}] {label} attempt {attempt}: INVALID {reason}")
                if attempt < MAX_ATTEMPTS:
                    queue.append((cond, idx, attempt + 1))
            else:
                bad_in_a_row = 0
                path = outdir / f"{cond}__{idx:03d}.csv"
                with path.open("w") as f:
                    f.write(f"# batch={a.batch}\n# condition={cond}\n# adc={a.adc}\n# rate={a.rate}\n")
                    f.write(f"# seconds={a.seconds}\n# core={a.core}\n# prio={a.prio}\n")
                    f.write(f"# rows={len(rows)}\n# firmware_end={end}\n")
                    f.write("delta_us,raw,status\n")
                    f.write("\n".join(rows) + "\n")
                rec["file"] = path.name
                rec["rows"] = len(rows)
                rec["firmware_end"] = end
                print(f"[{n}] {label}: ok, {len(queue)} left, {end}")
            manifest["runs"].append(rec)
            save_manifest()
            if bad_in_a_row >= MAX_CONSECUTIVE_INVALID:
                manifest["aborted"] = f"{bad_in_a_row} invalid runs in a row; last: {reason}"
                save_manifest()
                sys.exit("ABORT: " + manifest["aborted"])

        if state["on"]:
            board.cmd("wifi off")

    manifest["finished"] = now_iso()
    save_manifest()
    print("done ->", outdir)


if __name__ == "__main__":
    main()
