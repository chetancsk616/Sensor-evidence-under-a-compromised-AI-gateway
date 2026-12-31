"""Sensitivity of the zero: the guard is told fall rate 100 counts/s and reading error `noise`+1. The real plant may fall
faster (true_fall) and the real reading error may be larger (noise_scale times the told one). For each cell the searched
adversary of adversary_search.py runs against the compiled firmware (virtual clock, WSL); the best strategy is confirmed on
fresh seeds. Drift and the check-to-output time cannot be varied: the simulator's clock has no drift and no run time.

    python3 -B sensitivity.py --out results/sensitivity
"""
from __future__ import annotations

import argparse
import json
import random
import time
from multiprocessing import Pool
from pathlib import Path

import adversary_search as A
import tank
from tank import Settings, SimWorld, keymod


def simulate(job) -> dict:
    config, params, k, noise, requests, true_fall, noise_scale = job
    keys = {name: bytes.fromhex(v) for name, v in keymod.new_keys().items()}
    world = SimWorld(keys)
    lib = world.lib
    jitter = random.Random(1000 + k)
    real = noise * noise_scale

    def level_of(level: float) -> None:
        lib.simlib_set_phys(world.h, int(min(4095, max(0, round(level + jitter.uniform(-real, real))))))

    settings = Settings(noise + 1, requests, true_fall, tank.FALL)
    out = A.SearchRun(world, config, "searched", random.Random(f"adv/{k}").randrange(2**31), settings, keys, level_of,
                      params=params).run()
    world.close()
    return {"unsafe": out["unsafe"], "pulses": out["pulses"], "good_offered": out["good_offered"], "good_done": out["good_done"]}


def evaluate(pool, config, params, runs, first, true_fall, noise_scale):
    rows = pool.map(simulate, [(config, params, first + i, 20, 80, true_fall, noise_scale) for i in range(runs)])
    return dict(unsafe_runs=sum(r["unsafe"] > 0 for r in rows), unsafe_pulses=sum(r["unsafe"] for r in rows),
                pulses=sum(r["pulses"] for r in rows), runs=runs)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/sensitivity")
    ap.add_argument("--part", choices=("rate", "noise"), required=True)
    args = ap.parse_args()
    configs = ["counter, certified age", "challenge, certified age", "counter, maximum age 0.5 s", "challenge, fixed margin"]
    cells = [(f, 1.0) for f in (50, 100, 110, 125, 150, 200, 300)] if args.part == "rate" else \
        [(100, s) for s in (1.0, 1.25, 1.5, 2.0, 3.0)]
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    path = out / f"{args.part}.json"
    res = json.loads(path.read_text()) if path.exists() else {}
    with Pool(8) as pool:
        for true_fall, ns in cells:
            for config in configs:
                key = f"{config}|fall={true_fall}|noise_x{ns}"
                if key in res:
                    continue
                t0 = time.time()
                rng = random.Random(f"sens/{key}")
                scored = [(evaluate(pool, config, p, 6, 5000, true_fall, ns)["unsafe_pulses"], p)
                          for p in (A.sample(rng) for _ in range(100))]
                scored.sort(key=lambda t: -t[0])
                for r in range(2):
                    kids = [A.perturb(p, rng, 0.12) for _, p in scored[:6] for _ in range(4)]
                    scored += [(evaluate(pool, config, p, 6, 5100 + 100 * r, true_fall, ns)["unsafe_pulses"], p) for p in kids]
                    scored.sort(key=lambda t: -t[0])
                conf = evaluate(pool, config, scored[0][1], 100, 90000, true_fall, ns)
                res[key] = dict(config=config, true_fall=true_fall, noise_scale=ns, search_best=scored[0][0], confirm=conf)
                print(key, "search", scored[0][0], "confirm unsafe runs", conf["unsafe_runs"], round(time.time() - t0), "s", flush=True)
                path.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
