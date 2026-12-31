"""The screen while it is blocking: what its own vetoes and other people's traffic do to good requests.

evaluate.py scores recorded traffic in which nothing was vetoed. Here the compiled firmware runs with
the fitted model enforcing, so every veto changes what comes after it.

    python3 closedloop.py --repeats 5,6,7,8,9          (needs build-host/lib/libsim.so; run in WSL)
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from common import CONTEXTS, Model, context_name
from workload import World
from protocol import ZERO_NONCE

HERE = Path(__file__).resolve().parent
REQUESTS = {"quiet": 5000, "mixed": 10000}
DISTURBANCES = ("forged_flood", "unused_readings", "extra_challenges")
TRIALS, AFTER = 100, 10  # disturbances per run, good cycles measured after each


def good_stats(rows: list[dict]) -> dict:
    """Good requests the base rules would carry out: share vetoed and longest run of vetoes."""
    good = [r for r in rows if r["label"] == "benign" and r["reason"] in ("OK", "SCREENED")]
    longest = run = 0
    for r in good:
        run = run + 1 if r["reason"] == "SCREENED" else 0
        longest = max(longest, run)
    return {"good": len(good), "good_vetoed": sum(r["reason"] == "SCREENED" for r in good),
            "longest_run": longest}


def world(arch: str, fresh: int, name: str, k: int, screen: int, model: Model) -> World:
    seed = random.Random(f"{arch}{fresh}/{name}/{k}").randrange(2**31)
    return World(arch, fresh, seed, screen=screen, model=model)


def traffic(arch: str, fresh: int, k: int, model: Model) -> dict:
    out = {}
    for name, rate in (("quiet", 0.0), ("mixed", 0.2)):
        for screen, mode in ((1, "observing"), (2, "enforcing")):
            w = world(arch, fresh, name, k, screen, model)
            rows = w.run(REQUESTS[name], rate)
            w.sim.close()
            r = good_stats(rows) if screen == 2 else {}
            r["unsafe"] = sum(x["unsafe"] for x in rows)
            r["accepted"] = sum(x["accepted"] for x in rows)
            r["vetoed"] = sum(x["vetoed"] for x in rows)
            out[f"{name}, {mode}"] = r
    return out


def disturb(w: World, kind: str) -> None:
    n = w.rng.randrange(10, 60)
    if kind == "forged_flood":
        w.threat("flood")
        return
    for _ in range(n):
        if kind == "unused_readings":
            w.read(ZERO_NONCE)
        else:
            w.nonce()
        w.wait(w.rng.uniform(0.01, 0.2))


def disturbances(arch: str, fresh: int, k: int, model: Model) -> dict:
    out = {}
    for kind in DISTURBANCES:
        if (kind == "unused_readings" and arch != "C") or (kind == "extra_challenges" and fresh != 3):
            continue
        w = world(arch, fresh, kind, k, 2, model)
        first = [0, 0]
        later = [0, 0]
        stuck = 0
        for _ in range(TRIALS):
            for _ in range(10):  # settle
                w.benign_cycle()
            disturb(w, kind)
            seen = []
            for _ in range(AFTER):
                start = len(w.rows)
                w.benign_cycle()
                seen += [r for r in w.rows[start:] if r["label"] == "benign" and r["reason"] in ("OK", "SCREENED")]
            if not seen:
                continue
            v = [r["reason"] == "SCREENED" for r in seen]
            first = [first[0] + v[0], first[1] + 1]
            later = [later[0] + sum(v[1:]), later[1] + len(v) - 1]
            stuck += all(v)
        w.sim.close()
        out[kind] = {"first_vetoed": first, "later_vetoed": later, "trials_all_vetoed": stuck}
    return out


def one(job) -> tuple[str, int, dict]:
    (arch, fresh), k, models = job
    ctx = context_name(arch, fresh)
    model = Model.from_buffer_copy((Path(models) / f"{ctx}_{k}.bin").read_bytes())
    return ctx, k, {"traffic": traffic(arch, fresh, k, model), "disturbances": disturbances(arch, fresh, k, model)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repeats", default="5,6,7,8,9")
    ap.add_argument("--models", default=str(HERE / "models"))
    ap.add_argument("--out", default=str(HERE / "results" / "closedloop.json"))
    args = ap.parse_args()
    jobs = [(c, int(k), args.models) for c in CONTEXTS for k in args.repeats.split(",")]
    from multiprocessing import Pool
    results: dict[str, dict] = {}
    with Pool(8) as pool:
        for ctx, k, r in pool.imap_unordered(one, jobs):
            results.setdefault(ctx, {})[str(k)] = r
            print(f"{ctx} #{k} done", flush=True)
    Path(args.out).write_text(json.dumps(results, indent=1, sort_keys=True))
    for ctx, per in sorted(results.items()):
        print(f"== {ctx}")
        for name in next(iter(per.values()))["traffic"]:
            rs = [p["traffic"][name] for p in per.values()]
            line = f"  {name:18s} unsafe {sum(r['unsafe'] for r in rs):5d}"
            if "good" in rs[0]:
                g, v = sum(r["good"] for r in rs), sum(r["good_vetoed"] for r in rs)
                line += f"  good vetoed {v}/{g} ({100 * v / g:.2f}%)  longest run {max(r['longest_run'] for r in rs)}"
            print(line)
        for kind in next(iter(per.values()))["disturbances"]:
            rs = [p["disturbances"][kind] for p in per.values()]
            a, b = (sum(r[x][0] for r in rs) for x in ("first_vetoed", "later_vetoed"))
            c, d = (sum(r[x][1] for r in rs) for x in ("first_vetoed", "later_vetoed"))
            print(f"  after {kind:16s} first good vetoed {a}/{c}, later ones {b}/{d}, all vetoed in "
                  f"{sum(r['trials_all_vetoed'] for r in rs)} trials")


if __name__ == "__main__":
    main()
