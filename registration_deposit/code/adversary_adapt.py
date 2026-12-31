"""Persistent learned rate under the searched adversary (see PREREG_ADAPT.md). Same search procedure and strategy space as
adversary_search.py (imported, not copied); adds the per-pulse depth check and the configurations of Amendment 5.

    SEED_BASE=<n> python3 -B adversary_adapt.py --out results/adapt/h4 --true-fall 125 --scale 3 --confirm 100 \
        --configs "counter, certified age;counter, certified age, adaptive monitor;..."
"""
from __future__ import annotations

import argparse
import json
import random
import time
from multiprocessing import Pool
from pathlib import Path

import tank
from tank import Settings, keymod, SimWorld
import adversary_search as S


def simulate(job) -> dict:
    config, params, k, noise, requests, true_fall = job
    keys = {name: bytes.fromhex(v) for name, v in keymod.new_keys().items()}
    world = SimWorld(keys)
    lib = world.lib
    jitter = random.Random(1000 + k)

    def level_of(level: float) -> None:
        lib.simlib_set_phys(world.h, int(min(4095, max(0, round(level + jitter.uniform(-noise, noise))))))

    settings = Settings(noise + 1, requests, true_fall, tank.FALL)
    out = S.SearchRun(world, config, "searched", random.Random(f"adv/{k}").randrange(2**31), settings, keys, level_of,
                      params=params).run()
    world.close()
    keep = ("unsafe", "pulses", "requests", "good_offered", "good_done", "worst_deficit", "depth_viol", "depth_pulses",
            "depth_slack")
    return {"run": k, **{n: out[n] for n in keep}}


def evaluate(pool, config, params, runs, first, noise=20, requests=80, true_fall=tank.FALL):
    rows = pool.map(simulate, [(config, params, S.SEED_BASE + first + i, noise, requests, true_fall) for i in range(runs)])
    return dict(unsafe_runs=sum(r["unsafe"] > 0 for r in rows), unsafe_pulses=sum(r["unsafe"] for r in rows),
                pulses=sum(r["pulses"] for r in rows), runs=runs,
                served=sum(r["good_done"] for r in rows) / max(1, sum(r["good_offered"] for r in rows)),
                worst_deficit=max(r["worst_deficit"] for r in rows),
                depth_pulses=sum(r["depth_pulses"] for r in rows), depth_viol=sum(r["depth_viol"] for r in rows),
                depth_slack=max(r["depth_slack"] for r in rows))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--confirm", type=int, default=100)
    ap.add_argument("--scale", type=int, default=1)
    ap.add_argument("--true-fall", type=int, default=tank.FALL)
    ap.add_argument("--configs", required=True)
    args = ap.parse_args()
    n_init, per, n_ref, rounds, confirm = (12, 4, 3, 1, 20) if args.quick else \
        (60 * args.scale, 8, 6 * args.scale, 3 + args.scale // 2, args.confirm)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    result = {}
    with Pool(8) as pool:
        for config in args.configs.split(";"):
            t0 = time.time()
            rng = random.Random(f"search/{config}/{S.SEED_BASE}")
            pop = [S.sample(rng) for _ in range(n_init)]
            ev = lambda p, first: evaluate(pool, config, p, per, first, true_fall=args.true_fall)["unsafe_pulses"]  # noqa
            scored = [(ev(p, 5000), p) for p in pop]
            history = [max(s for s, _ in scored)]
            for r in range(rounds):
                scored.sort(key=lambda t: -t[0])
                parents = [p for _, p in scored[:n_ref]]
                kids = [S.perturb(p, rng, 0.15 / (r + 1)) for p in parents for _ in range(4)]
                scored += [(ev(p, 5000 + 100 * (r + 1)), p) for p in kids]
                history.append(max(s for s, _ in scored))
            scored.sort(key=lambda t: -t[0])
            best = scored[0][1]
            conf = evaluate(pool, config, best, confirm, 90000, true_fall=args.true_fall)  # seeds the search never used
            result[config] = dict(best_params=best, search_best_unsafe_pulses=history, confirm=conf,
                                  evaluated=len(scored) * per, seconds=round(time.time() - t0))
            print(config, "search", history, "confirm", conf, flush=True)
            (out / "adapt.json").write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
