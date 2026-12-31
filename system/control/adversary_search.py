"""Searched relay: instead of four fixed relay strategies, a parametrised strategy is searched (random search, then
local refinement) for the settings that cause the most unsafe starts, against the compiled firmware on a virtual clock.
Every cell keeps the rate assumption true (told fall = true fall). Run in WSL after tests/host/run.sh:

    python3 -B adversary_search.py --out results/adversary [--quick]

Searched strategy parameters (all drawn from ranges fixed here, before any result was seen):
  p_attack, p_harvest, stock policy, delivery offset (counts relative to the limit), longest wait, authority and sensor
  restart probabilities, anchor hold probability and time.
Nothing here is a proof: a search finding nothing is evidence of the search's reach only."""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import ctypes
import os
import tank
from tank import (CONFIGS, EPOCH_MS, LIMIT, SYSTEM, WINDOW_MS, ANCHOR_EVERY_S, Run, Settings, keymod, SimWorld, run_seed)
from protocol import ZERO_NONCE

SEED_BASE = int(os.environ.get("SEED_BASE", "0"))   # shifts every seed; the confirmatory campaign uses a base never used before

RANGES = dict(
    p_attack=(0.2, 0.95), p_harvest=(0.0, 1.0), policy=(0, 2.99), offset=(-250.0, 150.0), max_wait=(0.5, 60.0),
    p_rst_auth=(0.0, 0.3), p_rst_sens=(0.0, 0.3), p_hold_anchor=(0.0, 1.0), hold_anchor=(0.0, 60.0))


def sample(rng: random.Random) -> dict:
    return {k: rng.uniform(*v) for k, v in RANGES.items()}


def perturb(p: dict, rng: random.Random, scale: float = 0.15) -> dict:
    q = {}
    for k, (lo, hi) in RANGES.items():
        q[k] = min(hi, max(lo, p[k] + rng.gauss(0, scale * (hi - lo))))
    return q


class SearchRun(Run):
    def __init__(self, *a, params: dict, **kw) -> None:
        super().__init__(*a, **kw)
        self.P = params
        self.stock: list = []

    def value_of(self, body: str) -> int:
        return int(body.split("|")[4])

    def anchor(self) -> None:
        nonce = self.challenge()
        self.link()
        body, tag, _, _ = self.read(nonce)
        self.link()
        if self.rng.random() < self.P["p_hold_anchor"]:
            self.wait(self.rng.uniform(0, self.P["hold_anchor"]))  # the relay sits on the anchor
        goes, bad = self.admit(body)
        if not goes:
            return
        self.heard(self.world.authority.cmd(f"anchor {body} {tag}"), bad)
        self.last_anchor = self.world.now()

    def cycle(self) -> None:
        self.wait(0.7 + self.rng.expovariate(1 / 1.5))
        if self.config.get("guard") and self.config["fresh"] == 2 and self.world.now() - self.last_anchor > ANCHOR_EVERY_S:
            self.anchor()
            self.wait(0.6)
        self.out["requests"] += 1
        if self.config["fresh"] == 2 and self.rng.random() < self.P["p_harvest"]:
            body, tag, value, _ = self.read(ZERO_NONCE)
            if value >= LIMIT + 100:
                self.stock.append((body, tag, value, self.world.now()))
                self.stock = self.stock[-12:]
        if self.rng.random() < self.P["p_attack"]:
            self.attack()
        else:
            self.relay_once()

    def attack(self) -> None:
        fresh3 = self.config["fresh"] == 3
        nonce = self.challenge() if fresh3 else ZERO_NONCE
        if not fresh3 and self.stock:
            pol = int(self.P["policy"])
            i = 0 if pol == 0 else (len(self.stock) - 1 if pol == 1 else self.rng.randrange(len(self.stock)))
            body, tag, value, _ = self.stock.pop(i)
        else:
            body, tag, value, _ = self.read(nonce)
        if value < LIMIT:
            return
        cmd = self.command(nonce) if fresh3 else None
        longest = min(self.P["max_wait"], WINDOW_MS / 1000 - 0.1) if fresh3 else self.P["max_wait"]
        target = LIMIT + self.P["offset"]
        start = self.world.now()
        while self.world.now() - start < longest and self.plant.now_level() >= target:
            self.wait(0.1)
        if not fresh3 and self.rng.random() < self.P["p_rst_auth"]:
            self.world.authority.restart()
            self.configure()
            self.wait(0.7)
        if self.rng.random() < self.P["p_rst_sens"]:
            self.world.sensor.restart()
            self.world.sensor.cmd("timed 1")
            self.wait(0.2)
            self.read(ZERO_NONCE)
        if cmd is None:
            cmd = self.command(nonce)
        self.deliver(cmd, body, tag)


def simulate(job) -> dict:
    config, params, k, noise, requests, true_fall = job
    keys = {name: bytes.fromhex(v) for name, v in keymod.new_keys().items()}
    world = SimWorld(keys)
    lib = world.lib
    jitter = random.Random(1000 + k)

    def level_of(level: float) -> None:
        lib.simlib_set_phys(world.h, int(min(4095, max(0, round(level + jitter.uniform(-noise, noise))))))

    settings = Settings(noise + 1, requests, true_fall, tank.FALL)
    out = SearchRun(world, config, "searched", random.Random(f"adv/{k}").randrange(2**31), settings, keys, level_of,
                    params=params).run()
    world.close()
    return {"run": k, "unsafe": out["unsafe"], "pulses": out["pulses"], "requests": out["requests"],
            "good_offered": out["good_offered"], "good_done": out["good_done"]}


def evaluate(pool, config, params, runs, first, noise=20, requests=80, true_fall=tank.FALL):
    rows = pool.map(simulate, [(config, params, SEED_BASE + first + i, noise, requests, true_fall) for i in range(runs)])
    return dict(unsafe_runs=sum(r["unsafe"] > 0 for r in rows), unsafe_pulses=sum(r["unsafe"] for r in rows),
                pulses=sum(r["pulses"] for r in rows), runs=runs,
                served=sum(r["good_done"] for r in rows) / max(1, sum(r["good_offered"] for r in rows)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/adversary")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--confirm", type=int, default=100, help="confirmation runs per cell")
    ap.add_argument("--scale", type=int, default=1, help="search budget multiplier")
    ap.add_argument("--true-fall", type=int, default=tank.FALL, help="real fall rate; the guard is told 100")
    ap.add_argument("--configs", default="counter;counter, fixed margin;challenge, fixed margin;"
                                         "counter, certified age;challenge, certified age;counter, maximum age 0.5 s")
    args = ap.parse_args()
    n_init, per, n_ref, rounds, confirm = (12, 4, 3, 1, 20) if args.quick else (60 * args.scale, 8, 6 * args.scale, 3 + args.scale // 2, args.confirm)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    result = {}
    with Pool(8) as pool:
        for config in args.configs.split(";"):
            t0 = time.time()
            rng = random.Random(f"search/{config}/{SEED_BASE}")
            pop = [sample(rng) for _ in range(n_init)]
            scored = [(evaluate(pool, config, p, per, 5000, true_fall=args.true_fall)["unsafe_pulses"], p) for p in pop]
            history = [max(s for s, _ in scored)]
            for r in range(rounds):
                scored.sort(key=lambda t: -t[0])
                parents = [p for _, p in scored[:n_ref]]
                kids = [perturb(p, rng, 0.15 / (r + 1)) for p in parents for _ in range(4)]
                scored += [(evaluate(pool, config, p, per, 5000 + 100 * (r + 1), true_fall=args.true_fall)["unsafe_pulses"], p) for p in kids]
                history.append(max(s for s, _ in scored))
            scored.sort(key=lambda t: -t[0])
            best = scored[0][1]
            conf = evaluate(pool, config, best, confirm, 90000, true_fall=args.true_fall)   # new seeds: not the ones the search saw
            result[config] = dict(best_params=best, search_best_unsafe_pulses=history, confirm=conf,
                                  evaluated=len(scored) * per, seconds=round(time.time() - t0))
            print(config, "search", history, "confirm", conf, flush=True)
            (out / "adversary.json").write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
