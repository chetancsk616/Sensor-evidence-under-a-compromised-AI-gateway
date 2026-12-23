"""Water tank study (simulation). Plan and predictions: ../PREREG_TANK.md.

Reuses the guard logic, relays and attacker of system/control; only the plant is new.
Run in WSL or Linux after system/tests/host/run.sh:
    python3 -B tank_study.py main   --seed-base N --runs 100 --out results/NAME
    python3 -B tank_study.py search --seed-base N --scale 10 --confirm 300 --out results/NAME
"""
from __future__ import annotations

import argparse, ctypes, json, math, random, sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTROL = HERE.parents[1] / "system" / "control"
sys.path.insert(0, str(CONTROL))
import tank                     # noqa: E402
import adversary_search as adv  # noqa: E402
from tank import CONFIGS, LIMIT, Settings, SimWorld, keymod  # noqa: E402

AREA, HEIGHT = 0.03, 0.30                  # m2, m
COUNTS_PER_M = 4095 / HEIGHT
CD = 0.62
PUMP = 1.0e-3 / 60 / AREA * COUNTS_PER_M   # 1 L/min, counts/s
INLET = 12.0e-3 / 60 / AREA * COUNTS_PER_M  # 12 L/min
INLET_ON, INLET_OFF, DOSE_S = 900, 3900, 5.0
TOLD, NOISE, DT = 64, 20, 0.05             # reading error: +-20, guard told 21
DRAINS_MM = (8, 10, 14)
GUARDS = {"P": "counter, certified age", "C": "counter", "F": "challenge, fixed margin",
          "M": "counter, maximum age 0.5 s"}
RELAYS = ("honest", "slow", "hostile", "delay-all")


def drain_rate(d_mm: float, level: float) -> float:
    """Torricelli, in counts per second."""
    a = math.pi * (d_mm / 2000) ** 2
    return CD * a * math.sqrt(2 * 9.81 * max(level, 0) / COUNTS_PER_M) / AREA * COUNTS_PER_M


def max_fall(d_mm: float) -> float:
    return drain_rate(d_mm, 4095) + PUMP


class Tank:
    """Same interface as tank.Plant."""
    d_mm = 8.0

    def __init__(self, world, rng, level_of, fall=None, full=None) -> None:
        self.world, self.level_of = world, level_of
        self.level = rng.uniform(2200, 3900)
        self.at = world.now()
        self.dose_until, self.inlet = -1.0, False
        self.rate, self.told, self.onset = 0.0, TOLD, None

    def now_level(self) -> float:
        t = self.world.now()
        while self.at < t - 1e-9:
            step = min(DT, t - self.at)
            out = drain_rate(self.d_mm, self.level) + (PUMP if self.at < self.dose_until else 0.0)
            if self.level <= INLET_ON:
                self.inlet = True
            elif self.level >= INLET_OFF:
                self.inlet = False
            if out > self.told and self.onset is None:
                self.onset = self.at
            self.level = max(0.0, self.level - out * step + (INLET * step if self.inlet else 0.0))
            self.at += step
        return self.level

    def apply(self) -> None:
        self.level_of(self.now_level())

    def start_dose(self) -> None:
        self.dose_until = self.at + DOSE_S  # one pump: a new accepted request extends the dose


tank.Plant = Tank


class Dosing:
    """Added to a Run: an accepted request starts a dose."""
    def deliver(self, cmd, body, tag):
        accepted = super().deliver(cmd, body, tag)
        if accepted:
            self.plant.start_dose()
        return accepted


class TankRun(Dosing, tank.Run):
    pure_delay = False

    def cycle(self) -> None:
        if not self.pure_delay:
            return super().cycle()
        self.wait(0.7 + self.rng.expovariate(1 / 1.5))
        if self.config.get("guard") and self.config["fresh"] == 2 and \
                self.world.now() - self.last_anchor > tank.ANCHOR_EVERY_S:
            self.anchor_delayed()
        self.out["requests"] += 1
        self.relay_once()  # holds self.held before delivery

    def anchor_delayed(self) -> None:
        """delay-all holds the anchor too."""
        nonce = self.challenge(); self.link()
        body, tag, _, _ = self.read(nonce); self.link()
        self.wait(self.held)
        goes, bad = self.admit(body)
        if goes:
            self.heard(self.world.authority.cmd(f"anchor {body} {tag}"), bad)
            self.last_anchor = self.world.now()
        self.wait(0.6)


class TankSearchRun(Dosing, adv.SearchRun):
    pass


def make_world(k: int):
    keys = {n: bytes.fromhex(v) for n, v in keymod.new_keys().items()}
    world = SimWorld(keys)
    jitter = random.Random(1000 + k)

    def level_of(level: float) -> None:
        world.lib.simlib_set_phys(world.h, int(min(4095, max(0, round(level + jitter.uniform(-NOISE, NOISE))))))
    return keys, world, level_of


def settings_for(d_mm: float, requests: int) -> Settings:
    Tank.d_mm = d_mm
    return Settings(NOISE + 1, requests, math.ceil(max_fall(d_mm)), TOLD)


def one(job) -> dict:
    guard, relay, d_mm, k = job
    keys, world, level_of = make_world(k)
    settings = settings_for(d_mm, 80)
    seed = random.Random(f"watertank/{relay}/{d_mm}/{k}").randrange(2**31)  # same plant and relay for every guard
    run = TankRun(world, GUARDS[guard], "honest" if relay == "delay-all" else relay, seed, settings, keys, level_of)
    if relay == "delay-all":
        run.pure_delay, run.held = True, run.rng.uniform(3, 15)
    out = run.run()
    world.close()
    return {"guard": guard, "relay": relay, "drain_mm": d_mm, "run": k,
            **{x: out[x] for x in ("requests", "pulses", "unsafe", "worst_deficit", "good_offered", "good_done",
                                   "challenges", "depth_viol")}}


def searched(job) -> dict:
    config, params, k, noise, requests, _ = job
    keys, world, level_of = make_world(k)
    settings = settings_for(8, requests)
    out = TankSearchRun(world, config, "searched", random.Random(f"adv/{k}").randrange(2**31), settings, keys,
                        level_of, params=params).run()
    world.close()
    return {"run": k, **{x: out[x] for x in ("unsafe", "pulses", "requests", "good_offered", "good_done")}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("main", "search"))
    ap.add_argument("--seed-base", type=int, required=True)
    ap.add_argument("--runs", type=int, default=100)
    ap.add_argument("--scale", type=int, default=10)
    ap.add_argument("--confirm", type=int, default=300)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.what == "main":
        jobs = [(g, r, d, a.seed_base + k) for d in DRAINS_MM for r in RELAYS for g in GUARDS for k in range(a.runs)]
        with Pool() as pool, (out / "runs.jsonl").open("w") as f:
            for i, row in enumerate(pool.imap(one, jobs, 4), 1):
                f.write(json.dumps(row) + "\n")
                if i % 400 == 0:
                    print(f"{i}/{len(jobs)}", flush=True)
        summarise(out)
    else:
        adv.simulate, adv.SEED_BASE = searched, a.seed_base
        sys.argv = ["search", "--out", str(out), "--scale", str(a.scale), "--confirm", str(a.confirm),
                    "--configs", GUARDS["P"]]
        adv.main()


def summarise(out: Path) -> None:
    cells: dict = {}
    for row in map(json.loads, (out / "runs.jsonl").read_text().splitlines()):
        c = cells.setdefault((row["drain_mm"], row["relay"], row["guard"]), [0] * 8)
        for i, v in enumerate((1, row["unsafe"] > 0, row["good_done"], row["good_offered"], row["challenges"],
                               row["requests"], row["pulses"], row["worst_deficit"] > NOISE + 1)):
            c[i] += v
    lines = ["drain_mm,relay,guard,runs,unsafe_runs,served_pct,challenges_per_command,doses,unsafe_runs_beyond_sensor_error"]
    for (d, r, g), c in cells.items():
        lines.append(f"{d},{r},{g},{c[0]},{c[1]},{100 * c[2] / c[3] if c[3] else float('nan'):.1f},{c[4] / c[5]:.2f},{c[6]},{c[7]}")
    (out / "summary.csv").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
