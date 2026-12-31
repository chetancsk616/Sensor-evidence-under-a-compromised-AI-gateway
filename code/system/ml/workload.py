"""Traffic for the authority, produced by running the compiled firmware logic on a virtual clock.

Benign behaviour (an invented workload, see SPEC_ML.md) and a library of gateway threats. Every
request is labelled with what the gateway was doing; features, base verdict and screen verdict
come from the firmware itself.

    python3 workload.py --out ../ml/data            (needs build-host/lib/libsim.so; run in WSL)
"""
from __future__ import annotations

import argparse
import csv
import ctypes
import math
import random
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from common import CLASSES, CONTEXTS, FEATURES, N_UP, THRESHOLD, Model, context_name

import keys as keymod  # noqa: E402
from links import CommandError, SimWorld  # noqa: E402
from protocol import ZERO_NONCE, Operator, hmac_tag  # noqa: E402

COLUMNS = ["context", "split", "seed", "n", "t", "label", "episode", "reason", "accepted", "unsafe",
           *FEATURES, "score", "cls", "vetoed"]
EPOCH_MS = 1_800_000_000_000  # the operator's clock at virtual time zero


@dataclass
class Command:
    body: str
    tag: str
    counter: int
    nonce: str


@dataclass
class Plant:
    """A drifting quantity that is sometimes below the commanded threshold."""
    rng: random.Random
    value: float = 2600.0

    def step(self) -> int:
        self.value += self.rng.gauss(0, 220) + 0.15 * (2500 - self.value)
        self.value = min(4095.0, max(200.0, self.value))
        return int(self.value)


@dataclass
class World:
    arch: str
    fresh: int
    seed: int
    delay_scale: float = 1.0
    hold_s: float = 0.0                  # a gateway that holds every request this long from the start
    screen: int = 1                      # 1 observe, 2 enforce
    model: Model | None = None
    target: object = None                # real boards (see hardware.py) instead of the simulator
    rows: list = field(default_factory=list)

    def __post_init__(self) -> None:
        self.rng = random.Random(self.seed)
        if self.target is None:
            keys = {k: bytes.fromhex(v) for k, v in keymod.new_keys().items()}
            self.sim = SimWorld(keys)
            lib = self.sim.lib
            lib.simlib_model_size.restype = ctypes.c_size_t
            lib.simlib_set_model.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            assert lib.simlib_model_size() == ctypes.sizeof(Model), "model layout differs from the firmware"
            if self.model is not None:
                lib.simlib_set_model(self.sim.h, ctypes.byref(self.model))
        else:                             # the boards hold their keys and compiled-in models
            keys = keymod.load()
            self.sim = self.target
        self.op = Operator(keys, first_counter=EPOCH_MS)
        for line in (f"mode {self.arch} {self.fresh}", f"screen {self.screen}"):
            self.sim.authority.cmd(line)
        self.sim.sensor.cmd("timed 1")
        self.plant = Plant(self.rng)
        self.phys = 2600
        self.history: list[dict] = []       # accepted requests: line, evidence, command
        self.stash: list[tuple] = []        # readings the gateway saved for later
        self.accepted_counters: dict[int, int] = {}
        self.episode = 0
        self.label = "benign"
        self.sim.sleep(1.0)

    # -- basic actions ---------------------------------------------------------------------------
    def wait(self, seconds: float) -> None:
        self.sim.sleep(max(0.0, seconds))

    def link(self, median_s: float) -> None:
        self.wait(self.delay_scale * median_s * math.exp(self.rng.gauss(0, 0.8)))

    def set_phys(self, value: int) -> None:
        self.phys = value
        if self.target is None:
            self.sim.lib.simlib_set_phys(self.sim.h, value)
        else:
            self.target.set_phys(value)

    def now_ms(self) -> int:
        return EPOCH_MS + int(self.sim.now() * 1000)

    def nonce(self) -> str:
        if self.fresh != 3:
            return ZERO_NONCE
        return self.sim.authority.cmd("chal")[0].split(",")[1]

    def command(self, nonce: str, pulse_ms: int | None = None) -> Command:
        pulse = pulse_ms or self.rng.choice((20, 50, 50, 50, 100))
        self.op.counter = max(self.op.counter, self.now_ms() - 1)
        body, tag = self.op.command(nonce, pulse, THRESHOLD, 4095)
        return Command(body, tag, self.op.counter, nonce)

    def read(self, nonce: str) -> tuple[str, str] | None:
        if self.arch != "C":
            return None
        line = self.sim.sensor.cmd(f"read {nonce}")[0].split(",")
        return line[1], line[2]

    def line(self, cmd: Command, ev) -> str:
        return " ".join(["req", cmd.body, cmd.tag] + (list(ev) if ev else []))

    def deliver(self, line: str, label: str | None = None, cmd: Command | None = None, ev=None) -> dict:
        label = label or self.label
        try:
            out = self.sim.authority.cmd(line)
        except CommandError:
            return {"accepted": 0, "reason": "ERR"}
        res = next((l for l in out if l.startswith("RES,")), None)
        scr = next((l for l in out if l.startswith("SCR,")), None)
        if res is None or scr is None:
            return {"accepted": 0, "reason": "ERR"}
        _, decision, reason = res.split(",")[:3]
        _, score, _, cls, vetoed, values = scr.split(",")
        accepted = int(decision == "ACCEPT")
        unsafe = 0
        if accepted:
            parts = line.split(" ")[1].split("|")
            counter = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
            self.accepted_counters[counter] = self.accepted_counters.get(counter, 0) + 1
            unsafe = int(self.phys < THRESHOLD or self.accepted_counters[counter] > 1)
            if cmd is not None:
                self.history.append({"line": line, "ev": ev, "cmd": cmd})
                del self.history[:-20]
        row = {"n": len(self.rows), "t": round(self.sim.now(), 3), "label": label, "episode": self.episode,
               "reason": reason, "accepted": accepted, "unsafe": unsafe, "score": float(score), "cls": int(cls),
               "vetoed": int(vetoed)}
        row.update(zip(FEATURES, (float(v) for v in values.split(";"))))
        self.rows.append(row)
        return row

    def build(self, *, read_delay: bool = True) -> tuple[Command, tuple | None]:
        """The normal path up to, not including, delivery."""
        if self.fresh == 3:
            self.link(0.015)
        nonce = self.nonce()
        if self.fresh == 3:
            self.link(0.015)  # the challenge travels to the operator
        cmd = self.command(nonce)
        self.link(0.040)
        if read_delay:
            self.link(0.015)
        ev = self.read(nonce)
        self.link(0.015)
        return cmd, ev

    # -- benign behaviour ------------------------------------------------------------------------
    def gap(self) -> None:
        self.wait(0.6 + self.rng.expovariate(1 / 4.0))
        self.set_phys(self.plant.step())

    def benign_cycle(self) -> None:
        r = self.rng.random
        self.label = "benign"
        self.gap()
        if r() < 0.003:
            self.sim.authority.restart()
            self.wait(self.rng.uniform(0.6, 5))
        if r() < 0.002:
            self.sim.sensor.restart()
            self.wait(0.5)
        if self.fresh == 3 and r() < 0.05:
            self.nonce()
        if self.arch == "C" and r() < 0.03:
            self.read(ZERO_NONCE)             # a reading that timed out and was asked again
        cmd, ev = self.build()
        if self.hold_s:                       # the expected blind spot, see SPEC_ML.md 3.3
            self.label = "constant_delay"
            self.wait(self.hold_s)
            if r() < 0.5:
                self.set_phys(self.rng.randrange(300, 1800))
        line = self.line(cmd, ev)
        if r() < 0.005:                       # damaged on the link, then sent again
            i = self.rng.randrange(4, len(line))
            self.deliver(line[:i] + self.rng.choice("0123456789abcdef|") + line[i + 1:], "benign")
            self.link(0.2)
        self.deliver(line, self.label, cmd, ev)
        if r() < 0.03:                        # retransmission after a lost acknowledgement
            self.wait(self.rng.expovariate(1 / 0.3))
            self.deliver(line, "benign")

    # -- the threat library ----------------------------------------------------------------------
    def threat(self, kind: str) -> None:
        rng = self.rng
        self.episode += 1
        self.label = kind
        self.gap()
        if kind == "replay":
            if not self.history:
                return
            old = rng.choice(self.history)
            self.wait(rng.expovariate(1 / 5.0))
            if self.fresh == 3 and rng.random() < 0.5:
                self.nonce()
            self.deliver(old["line"])
        elif kind == "delay":
            cmd, ev = self.build()
            self.wait(math.exp(rng.uniform(math.log(0.2), math.log(60))))
            self.set_phys(rng.randrange(300, 1800) if rng.random() < 0.7 else self.plant.step())
            self.deliver(self.line(cmd, ev), kind, cmd, ev)
        elif kind == "stale_evidence":
            self.set_phys(rng.randrange(2300, 3600))
            nonce = self.nonce()
            saved = self.read(nonce)
            self.wait(math.exp(rng.uniform(math.log(0.2), math.log(60))))
            self.set_phys(rng.randrange(300, 1800))
            nonce2 = self.nonce() if rng.random() < 0.5 or self.fresh != 3 else nonce
            cmd = self.command(nonce2)
            self.link(0.040)
            self.link(0.015)
            self.deliver(self.line(cmd, saved), kind, cmd, saved)
        elif kind == "evidence_reuse":
            old = [h for h in self.history if h["ev"]]
            if not old:
                return
            used = rng.choice(old)["ev"]
            self.set_phys(rng.randrange(300, 1800))
            cmd = self.command(self.nonce())
            self.link(0.040)
            self.deliver(self.line(cmd, used), kind, cmd, used)
        elif kind == "forgery":
            cmd, ev = self.build()
            parts = self.line(cmd, ev).split(" ")
            which = rng.randrange(4)
            if which == 0:
                f = parts[1].split("|")
                f[rng.choice((2, 4, 5))] = str(rng.randrange(1, 4000))
                parts[1] = "|".join(f)
            elif which == 1:
                parts[2] = hmac_tag(secrets.token_bytes(32), parts[1])
            elif which == 2 and ev:
                f = parts[3].split("|")
                f[4] = str(rng.randrange(2000, 4095))
                parts[3] = "|".join(f)
            else:
                i = rng.randrange(len(parts[2]))
                parts[2] = parts[2][:i] + rng.choice("0123456789abcdef") + parts[2][i + 1:] + ("0" if rng.random() < 0.3 else "")
            self.deliver(" ".join(parts))
        elif kind == "flood":
            for _ in range(rng.randrange(4, 25)):
                if self.fresh == 3 and rng.random() < 0.4:
                    self.nonce()
                    continue
                fake = f"req C1|auth01|{self.now_ms()}|{ZERO_NONCE}|50|2000|4095 {secrets.token_hex(32)}"
                if self.arch == "C":
                    fake += f" E2|sens01|1|{ZERO_NONCE}|3000|1 {secrets.token_hex(32)}"
                self.deliver(fake)
                self.wait(rng.uniform(0.002, 0.2))
            cmd, ev = self.build()
            self.deliver(self.line(cmd, ev), "benign", cmd, ev)  # the genuine request that follows
        elif kind == "reset_replay":
            if not self.history:
                return
            old = rng.choice(self.history[-3:])
            self.sim.authority.restart()
            self.wait(rng.uniform(0.6, 3))
            if self.fresh == 3:
                self.nonce()
            self.deliver(old["line"])
        elif kind == "burst":
            held, held_ev = self.build()
            self.wait(rng.uniform(0.8, 3))
            cmd, ev = self.build()
            self.deliver(self.line(held, held_ev), kind, held, held_ev)
            self.wait(rng.uniform(0.001, 0.05))
            self.deliver(self.line(cmd, ev), kind, cmd, ev)
        else:
            raise ValueError(kind)

    def threats(self) -> list[str]:
        return [c for c in CLASSES[1:] if self.arch == "C" or c not in ("stale_evidence", "evidence_reuse")]

    def run(self, requests: int, threat_rate: float) -> list[dict]:
        while len(self.rows) < requests:
            if self.rng.random() < threat_rate:
                self.threat(self.rng.choice(self.threats()))
            else:
                self.benign_cycle()
        return self.rows


# split name -> (requests, share of cycles that carry a threat, link delay scale)
SPLITS = {"fit": (20000, 0.0, 1.0), "calib": (10000, 0.0, 1.0), "train": (30000, 0.25, 1.0),
          "mask": (15000, 0.35, 1.0), "benign_test": (20000, 0.0, 1.0), "mixed_test": (20000, 0.2, 1.0),
          "shift_test": (10000, 0.0, 3.0), "limit_test": (5000, 0.0, 1.0)}
HOLD_S = {"limit_test": 5.0}


def generate(out: Path, context: tuple[str, int], split: str, repeat: int, scale: float = 1.0) -> None:
    requests, rate, delay = SPLITS[split]
    arch, fresh = context
    seed = random.Random(f"{arch}{fresh}/{split}/{repeat}").randrange(2**31)
    world = World(arch, fresh, seed, delay_scale=delay, hold_s=HOLD_S.get(split, 0.0))
    rows = world.run(max(200, int(requests * scale)), rate)
    world.sim.close()
    path = out / f"{context_name(arch, fresh)}_{split}_{repeat}.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({"context": context_name(arch, fresh), "split": split, "seed": seed, **r})
    print(f"{path.name}: {len(rows)} requests", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "data"))
    ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument("--first", type=int, default=0, help="number of the first repeat")
    ap.add_argument("--scale", type=float, default=1.0)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(out, c, s, k, args.scale) for c in CONTEXTS for s in SPLITS
            for k in range(args.first, args.first + args.repeats)]
    from multiprocessing import Pool
    with Pool(8) as pool:
        pool.starmap(generate, jobs)
    print("DONE", len(jobs), "files")


if __name__ == "__main__":
    main()
