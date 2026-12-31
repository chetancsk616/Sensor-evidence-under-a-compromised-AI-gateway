"""The screen on the real boards: cost, agreement with the computer, and live traffic.

    python hardware.py --auth COM6 --sensor COM18 bench
    python hardware.py --auth COM6 --sensor COM18 traffic

Needs the applications flashed with screen_model.h from export_header.py (repeat 1).
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import time
from datetime import datetime
from pathlib import Path

import numpy as np

from common import CONTEXTS, FEATURES, N_FEATURES, REASONS, Model, context_name
from workload import World

from links import BoardError, CommandError, SerialLink  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "results" / "hardware"
REPEAT = 5
# (context, name, screen mode, requests, share of cycles with a threat)
RUNS = ((("C", 2), "benign", 1, 300, 0.0), (("C", 2), "mixed", 1, 400, 0.2), (("C", 2), "enforce", 2, 200, 0.3),
        (("C", 3), "benign", 1, 200, 0.0), (("C", 3), "mixed", 1, 300, 0.2),
        (("C", 3), "enforce", 2, 200, 0.3))


class Board:
    """One board whose settings are restored after every restart."""

    def __init__(self, port: str) -> None:
        self.link = SerialLink(port)
        self.settings: list[str] = []

    def cmd(self, text: str, timeout: float = 15.0) -> list[str]:
        return self.link.cmd(text, timeout)

    def configure(self) -> None:
        for line in self.settings:
            self.link.cmd(line)

    def restart(self) -> None:
        self.link.restart()
        self.configure()

    def recover(self) -> None:
        self.link.reconnect()
        self.link.hard_reset()
        self.configure()


class Target:
    """The interface workload.World expects, on the boards."""

    def __init__(self, auth: str, sensor: str) -> None:
        self.authority, self.sensor = Board(auth), Board(sensor)
        self.level = 2600

    def now(self) -> float:
        return time.perf_counter()

    def sleep(self, seconds: float) -> None:
        if seconds > 0:
            time.sleep(seconds)

    def set_phys(self, value: int) -> None:
        self.level = value
        self.sensor.cmd(f"stim {min(255, max(0, round(value / 15.15)))}")
        time.sleep(0.02)

    def start(self, arch: str, fresh: int, screen: int) -> None:
        self.authority.settings = [f"mode {arch} {fresh}", "order before", "journal 0", "window 2000",
                                   "cooldown 500", f"screen {screen}"]
        self.sensor.settings = ["timed 1"]
        for b in (self.authority, self.sensor):
            b.link.hard_reset()
            b.configure()
        self.authority.cmd("clear")

    def set_screen(self, screen: int) -> None:
        """Change the screen's mode, also for later restarts. The command forgets its history."""
        self.authority.settings = [s for s in self.authority.settings if not s.startswith("screen ")]
        self.authority.settings.append(f"screen {screen}")
        self.authority.cmd(f"screen {screen}")

    def recover(self) -> None:
        self.authority.recover()
        self.sensor.recover()
        self.set_phys(self.level)

    def close(self) -> None:
        self.authority.link.close()
        self.sensor.link.close()


def observed_pulses(target: Target) -> int:
    line = next(l for l in target.sensor.cmd("obs") if l.startswith("OBS,count,"))
    return int(line.split(",")[2])


class BoardWorld(World):
    check_wire = False
    mismatches = 0

    def deliver(self, line, label=None, cmd=None, ev=None) -> dict:
        if not self.check_wire:
            return super().deliver(line, label, cmd, ev)
        observed_pulses(self.sim)
        row = super().deliver(line, label, cmd, ev)
        time.sleep(0.13)
        row["pulses"] = observed_pulses(self.sim)
        self.mismatches += row["pulses"] != row["accepted"]
        return row


# ------------------------------------------------------------------------ the same arithmetic here
def score_model(m: Model, f: np.ndarray, reason: str) -> tuple[float, int]:
    """screen.c's scoring and classification, in single precision, from the model's bytes."""
    def steps(t, u, beta):
        if t.n == 0 or u < t.at[0]:
            return np.float32(0)
        k = int(np.searchsorted(np.array(t.at[: t.n], dtype=np.float32), u, side="right")) - 1
        v = np.float32(t.s[k])
        if k == t.n - 1 and beta > 0:
            v = np.float32(v + np.float32(np.float32(u - np.float32(t.at[k])) / beta))
        return v

    s = np.zeros(N_FEATURES, dtype=np.float32)
    for j in range(N_FEATURES):
        u, beta = np.float32(f[j]), np.float32(m.tail_beta[j])
        s[j] = steps(m.upper[j], u, beta)
        if m.two_sided & (1 << j):
            s[j] = max(s[j], steps(m.lower[j], -u, beta))
    counted = np.array([0 if m.name_only & (1 << j) else s[j] for j in range(N_FEATURES)], dtype=np.float32)
    score = np.float32(0)
    for v in np.sort(counted)[::-1][: m.top_k]:
        score = np.float32(score + v)
    # as in the firmware: the models have no input for the rate monitor's refusal
    r = REASONS.index("MARGIN" if reason == "BOUND_VIOLATED" else reason)
    x = np.zeros(len(m.weight[0]), dtype=np.float32)
    x[:N_FEATURES] = s
    x[N_FEATURES] = reason in ("BAD_FORM", "BAD_CMD_TAG", "BAD_CMD_FIELDS", "NOT_READY")
    x[N_FEATURES + 1] = reason in ("BAD_EV_TAG", "BAD_EV_FIELDS", "WRONG_NODE")
    x[N_FEATURES + 2 + r] = 1
    mask = m.mask[r] or (1 << len(m.bias)) - 1
    best, best_z = -1, np.float32(0)
    for c in range(len(m.bias)):
        if mask & (1 << c):
            z = np.float32(m.bias[c])
            for i, w in enumerate(m.weight[c]):
                z = np.float32(z + np.float32(np.float32(w) * x[i]))
            if best < 0 or z > best_z:
                best, best_z = c, z
    return float(score), best


def bench(target: Target) -> dict:
    target.start("C", 2, 1)
    lines = target.authority.cmd("screenbench 2000", timeout=120)
    times = np.array([[int(v) for v in l.split(",")[1:]] for l in lines if l.startswith("BENCH,")])
    info = {p[1]: int(p[2]) for p in (l.split(",") for l in lines) if p[0] == "INFO"}
    out = {"n": len(times), **info}
    for i, name in enumerate(("score_us", "classify_and_update_us")):
        col = times[:, i]
        out[name] = {"median": float(np.median(col)), "p99": float(np.percentile(col, 99)), "max": int(col.max())}
    sys_lines = target.authority.cmd("sys")
    out["authority_sys"] = [l for l in sys_lines if l.startswith("INFO")]
    return out


def traffic(target: Target, scale: float, only: str | None = None) -> list[dict]:
    """only: repeat just the runs of that name, keeping the other summaries."""
    saved = OUT / "traffic.json"
    summaries = json.loads(saved.read_text()) if only and saved.exists() else []
    for (arch, fresh), name, screen, requests, rate in RUNS:
        if only and name != only:
            continue
        ctx = context_name(arch, fresh)
        summaries = [s for s in summaries if (s["context"], s["run"]) != (ctx, name)]
        model = Model.from_buffer_copy((HERE / "models" / f"{ctx}_{REPEAT}.bin").read_bytes())
        requests = max(20, int(requests * scale))
        target.start(arch, fresh, screen)
        world = BoardWorld(arch, fresh, seed=7000 + 11 * fresh + len(name), target=target, screen=screen)
        world.check_wire = screen == 2
        lost, t0 = 0, time.monotonic()
        while len(world.rows) < requests:
            try:
                if world.rng.random() < rate:
                    world.threat(world.rng.choice(world.threats()))
                else:
                    world.benign_cycle()
            except (BoardError, CommandError, StopIteration, IndexError, ValueError) as e:
                lost += 1
                if lost > 60:
                    raise
                print(f"  {ctx} {name}: link fault, recovering ({type(e).__name__})", flush=True)
                target.recover()
        rows = world.rows
        path = OUT / f"{ctx}_{name}.csv"
        keys = ["n", "t", "label", "episode", "reason", "accepted", "unsafe", *FEATURES, "score", "cls", "vetoed",
                "pulses"]
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, keys, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        # agreement of the chip with the same arithmetic on the computer
        score_diff, class_diff, checked = [], 0, 0
        for r in rows:
            s, c = score_model(model, np.array([r[k] for k in FEATURES]), r["reason"])
            score_diff.append(abs(s - r["score"]))
            class_diff += c != r["cls"]
            checked += 1
        tau = model.tau
        benign = [r for r in rows if r["label"] == "benign"]
        threat = [r for r in rows if r["label"] != "benign"]
        open_threat = [r for r in threat if r["accepted"]]
        flagged = (lambda r: r["score"] > tau) if screen == 1 else (lambda r: bool(r["vetoed"]))
        summary = {"context": ctx, "run": name, "screen": screen, "requests": len(rows), "link_faults": lost,
                   "minutes": round((time.monotonic() - t0) / 60, 1), "tau": tau,
                   "benign": len(benign), "benign_flagged": sum(map(flagged, benign)),
                   "threat": len(threat), "threat_flagged": sum(map(flagged, threat)),
                   "agreement": {"checked": checked, "max_score_difference": max(score_diff),
                                 "class_differences": class_diff}}
        if screen == 1:
            summary.update(accepted_threat=len(open_threat), accepted_threat_flagged=sum(map(flagged, open_threat)),
                           unsafe=sum(r["unsafe"] for r in threat),
                           unsafe_flagged=sum(r["unsafe"] for r in threat if flagged(r)),
                           accepted_by_label={k: [sum(flagged(r) for r in open_threat if r["label"] == k),
                                                  sum(r["label"] == k for r in open_threat)]
                                              for k in sorted({r["label"] for r in open_threat})})
        else:
            summary.update(vetoed=sum(r["vetoed"] for r in rows), accepted=sum(r["accepted"] for r in rows),
                           unsafe_actuations=sum(r["unsafe"] for r in threat), wire_mismatches=world.mismatches,
                           pulses_after_veto=sum(r.get("pulses", 0) for r in rows if r["vetoed"]))
        summaries.append(summary)
        (OUT / "traffic.json").write_text(json.dumps(summaries, indent=1))
        print(json.dumps(summary), flush=True)
    return summaries


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auth", required=True)
    ap.add_argument("--sensor", required=True)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--only", choices=("benign", "mixed", "enforce"), help="repeat only these runs")
    ap.add_argument("what", choices=("bench", "traffic"))
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    target = Target(args.auth, args.sensor)
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    try:
        if args.what == "bench":
            out = {"when": stamp, **bench(target)}
            (OUT / "bench.json").write_text(json.dumps(out, indent=1))
            print(json.dumps(out, indent=1))
        else:
            traffic(target, args.scale, args.only)
            print("DONE")
    finally:
        target.close()


if __name__ == "__main__":
    main()
