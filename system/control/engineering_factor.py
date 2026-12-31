"""Cost of an engineering factor: the guard is told a fall rate f times the real one (real = 100 counts/s). For each f,
legitimate requests served (honest and slow relay) and unsafe runs (hostile relay), 100 runs of 80 requests per cell,
compiled firmware on a virtual clock (WSL). The searched adversary's worst cases are in adversary_search.py.

    python3 -B engineering_factor.py --out results/engineering_factor
"""
import argparse, json
from multiprocessing import Pool
from pathlib import Path
import tank

CONFIGS = ["counter, certified age", "challenge, certified age", "counter, maximum age 0.5 s", "challenge, fixed margin"]
RELAYS = ["honest", "slow", "hostile"]
FACTORS = [1.0, 1.1, 1.25, 1.5, 2.0, 3.0]


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="results/engineering_factor"); args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    res = {}
    with Pool(8) as pool:
        for f in FACTORS:
            told = int(round(100 * f))
            jobs = [(c, r, k, 20, 80, 100, told) for c in CONFIGS for r in RELAYS for k in range(100)]
            rows = pool.map(tank.simulate, jobs)
            for c in CONFIGS:
                cell = {}
                for r in RELAYS:
                    x = [row for row in rows if row["config"] == c and row["relay"] == r]
                    cell[r] = dict(unsafe_runs=sum(row["unsafe"] > 0 for row in x),
                                   served=round(sum(row["good_done"] for row in x) / max(1, sum(row["good_offered"] for row in x)), 4),
                                   challenges_per_request=round(sum(row["challenges"] for row in x) / max(1, sum(row["requests"] for row in x)), 3))
                res[f"{c}|f={f}"] = cell
                print(f"f={f:<4} {c:30} honest {cell['honest']['served']:.3f} slow {cell['slow']['served']:.3f} unsafe(h/s/host) "
                      f"{cell['honest']['unsafe_runs']}/{cell['slow']['unsafe_runs']}/{cell['hostile']['unsafe_runs']}", flush=True)
            (out / "engineering_factor.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
