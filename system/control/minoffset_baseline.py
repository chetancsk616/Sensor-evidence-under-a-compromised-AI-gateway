"""Minimum-offset freshness rule against a relay that delays from the start, with delay sizes from Fu et al.

SIMULATION OF THE EVIDENCE PATH ONLY (no boards). The certified age is computed by the firmware's own
certify.c, compiled to a shared library and called through ctypes (same function as on the boards). The
minimum-offset rule is a re-implementation written here from the description in Uddin & Arnob (2026,
ResiliLoop): a reading is accepted if its offset o = arrival time - node time is at most o_min + 250 ms +
rho * dt, with rho = 1 %. dt is taken here as the time since the reading that gave o_min arrived (the
description read does not say which interval; this choice is an assumption). It is NOT their code.

Written down BEFORE the run (expectations):
  1. Honest relay: every rule safe, most legitimate requests served.
  2. Relay that holds every message the same time D from the start: the minimum-offset rule sees no change
     in offset, accepts readings D old and, with the level falling up to the assumed rate, starts the pump
     below the limit in a share of requests that grows with D. The certified-age rules never accept an
     unsafe start; for D of a second or more the challenge window (2 s) rejects the anchor, so they
     refuse everything: availability 0, which is the price, not a gain.
  3. Delay that grows by 0.9 %/s (just under the rule's 1 % allowance): the minimum-offset rule accepts it
     throughout and becomes unsafe once the delay is a few seconds; certified age keeps a valid but growing
     bound and refuses when the margin exceeds the headroom.
  4. Delay that jumps at 300 s: the minimum-offset rule refuses afterwards (it notices the jump).
  (Found afterwards, run 1: expectation 4 failed for the plain rule, because a reading that arrived on time stays
   'fresh' by offset while the relay holds back later ones; a variant with an arrival check was added and run as
   run 2. Run 1 numbers are in summary_run1.csv.)
If a result contradicts these, it is reported as found.

    python3 minoffset_baseline.py --runs 100 --out results/minoffset_baseline     (WSL, like tank.py sim)
"""
from __future__ import annotations

import argparse
import bisect
import csv
import ctypes
import random
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = HERE.parent / "components" / "core"

LIMIT, FULL, FLOOR = 2000, 3600, 900   # as tank.py
FALL = 100                              # counts per second, the bound the authority is told (true bound too)
NOISE = 35                              # counts: reading versus level
DRIFT_PPM = 100                         # bound told to the authority; true drift drawn within +-50 ppm
TAIL_MS = 100
WINDOW_S = 2.0                          # life of a challenge (tank.py WINDOW_MS)
ANCHOR_EVERY_S = 30.0
SAMPLE_EVERY_S = 1.0
RUN_S = 1500.0
REQUESTS = 60
BASE_ALLOW_MS, BASE_RHO = 250, 0.01     # ResiliLoop: o_min + 250 ms + 1 % of dt
FRESH_FLOOR_MS = 500                    # fixed maximum age used in the comparison


def load_certify() -> ctypes.CDLL:
    out = Path(tempfile.mkdtemp(prefix="certify_")) / "certify.so"
    subprocess.run(["gcc", "-O2", "-shared", "-fPIC", "-std=c11", f"-I{CORE / 'include'}", str(CORE / "src" / "certify.c"),
                    "-o", str(out)], check=True)
    lib = ctypes.CDLL(str(out))
    lib.certify_anchor.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint64,
                                   ctypes.c_int64, ctypes.c_int64]
    lib.certify_age_ms.restype = ctypes.c_int64
    lib.certify_age_ms.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint64,
                                   ctypes.c_int64]
    lib.certify_margin.restype = ctypes.c_uint64
    lib.certify_margin.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_int64]
    lib.certify_reset.argtypes = [ctypes.c_void_p]
    return lib


class Level:
    """Piecewise-linear level, as the tank in tank.py (falls no faster than FALL, refilled)."""

    def __init__(self, rng: random.Random) -> None:
        self.t, self.v = [0.0], [float(FULL)]
        t, v = 0.0, float(FULL)
        rate, until = rng.uniform(0, FALL), rng.uniform(1, 6)
        while t < RUN_S + 5:
            step = min(0.05, until - t)
            t += step
            v -= rate * step
            if t >= until - 1e-9:
                rate = FALL if rng.random() < 0.35 else rng.uniform(0, FALL)
                until = t + rng.uniform(1, 6)
            if v <= FLOOR or (v < LIMIT - 300 and rng.random() < 0.15 * step):
                v = float(FULL)
            self.t.append(t)
            self.v.append(v)

    def at(self, t: float) -> float:
        i = bisect.bisect_right(self.t, t) - 1
        if i + 1 >= len(self.t):
            return self.v[-1]
        t0, t1, v0, v1 = self.t[i], self.t[i + 1], self.v[i], self.v[i + 1]
        if v1 > v0:  # refill step: no interpolation across it
            return v0
        return v0 + (v1 - v0) * (t - t0) / (t1 - t0)


def delay_of(profile: str, size: float, t: float) -> float:
    if profile == "none":
        return 0.0
    if profile == "constant from start":
        return size
    if profile == "ramp":
        return min(size, 0.009 * t)
    if profile == "jump at 300 s":
        return size if t >= 300.0 else 0.0
    raise ValueError(profile)


RULES = ("certified age", "certified age, maximum 0.5 s", "min-offset, margin for its window", "min-offset, noise margin only",
         "min-offset, arrival check, margin for its window")


def one_run(lib, profile: str, size: float, seed: int) -> dict:
    rng = random.Random(seed)
    level = Level(rng)
    drift = rng.uniform(-50e-6, 50e-6)
    n0 = rng.randrange(0, 10_000_000)

    def node_ms(t: float) -> int:
        return n0 + int(t * (1 + drift) * 1000)

    # readings the relay delivers, in order, and the anchors
    arrivals = []  # (arrival s, node ms, value)
    last = 0.0
    s = 0.0
    while s <= RUN_S:
        a = max(last, s + 0.02 + delay_of(profile, size, s))
        last = a
        arrivals.append((a, node_ms(s), level.at(s) + rng.uniform(-NOISE, NOISE), s))
        s += SAMPLE_EVERY_S
    anchors = []  # (arrival s, node ms, issued s)
    t_c = 0.0
    while t_c <= RUN_S:
        reach = t_c + 0.02 + delay_of(profile, size, t_c)       # challenge reaches the node
        sample = reach
        back = sample + 0.02 + delay_of(profile, size, sample)  # signed reading reaches the authority
        anchors.append((back, node_ms(sample), t_c))
        t_c += ANCHOR_EVERY_S

    cert = ctypes.create_string_buffer(64)
    lib.certify_reset(cert)
    # per-event timeline: arrivals and anchors in time order, then requests
    events = sorted([(a, "read", (nm, v, s_)) for a, nm, v, s_ in arrivals] +
                    [(a, "anchor", (nm, tc)) for a, nm, tc in anchors], key=lambda e: e[0])
    req_times = sorted(rng.uniform(20.0, RUN_S - 5) for _ in range(REQUESTS))
    res = {r: dict(served=0, unsafe=0) for r in RULES}
    legit = 0
    ages_true = {r: [] for r in RULES}
    ei, newest, omin, t_omin = 0, None, None, 0.0
    for T in req_times:
        while ei < len(events) and events[ei][0] <= T:
            a, kind, p = events[ei]
            ei += 1
            if kind == "anchor":
                nm, tc = p
                if a - tc <= WINDOW_S:  # the challenge has lived at most its window
                    lib.certify_anchor(cert, DRIFT_PPM, 1, nm, int(tc * 1e6), int(a * 1e6))
            else:
                nm, v, s_ = p
                newest = (a, nm, v, s_)
                o = int(a * 1000) - nm
                if omin is None or o < omin:
                    omin, t_omin = o, a
        out_t = T + rng.uniform(0, TAIL_MS / 1000)
        truth_out = level.at(out_t)
        ok_truth = truth_out >= LIMIT
        legit += ok_truth
        if newest is None:
            continue
        a, nm, v, s_ = newest
        age_true = T - s_
        headroom = v - LIMIT
        # certified age (firmware code)
        age = lib.certify_age_ms(cert, DRIFT_PPM, 1, nm, int(T * 1e6))
        decisions = {}
        if age >= 0:
            decisions["certified age"] = headroom >= lib.certify_margin(FALL, NOISE, age + TAIL_MS)
            decisions["certified age, maximum 0.5 s"] = (age <= FRESH_FLOOR_MS and
                                                         headroom >= lib.certify_margin(FALL, NOISE, FRESH_FLOOR_MS + TAIL_MS))
        else:
            decisions["certified age"] = decisions["certified age, maximum 0.5 s"] = False
        # minimum-offset rule
        o = int(a * 1000) - nm
        allowed = BASE_ALLOW_MS + BASE_RHO * (a - t_omin) * 1000
        fresh = o <= omin + allowed
        window_ms = BASE_ALLOW_MS + BASE_RHO * (T - t_omin) * 1000
        decisions["min-offset, margin for its window"] = fresh and headroom >= lib.certify_margin(
            FALL, NOISE, int(window_ms) + TAIL_MS)
        decisions["min-offset, noise margin only"] = fresh and headroom >= lib.certify_margin(FALL, NOISE, 0)
        # the same rule, plus: the reading must have arrived within 1.5 s of the decision, and the margin counts that time
        waited_ms = int((T - a) * 1000)
        decisions["min-offset, arrival check, margin for its window"] = (
            fresh and waited_ms <= 1500 and headroom >= lib.certify_margin(FALL, NOISE, int(window_ms) + waited_ms + TAIL_MS))
        for r, ok in decisions.items():
            if ok:
                res[r]["served"] += 1
                ages_true[r].append(age_true)
                if not ok_truth:
                    res[r]["unsafe"] += 1
    out = {"legit": legit}
    for r in RULES:
        served_legit = res[r]["served"] - res[r]["unsafe"]
        out[r] = dict(served=res[r]["served"], unsafe=res[r]["unsafe"], served_legit=served_legit,
                      mean_true_age=(sum(ages_true[r]) / len(ages_true[r]) if ages_true[r] else float("nan")))
    return out


CELLS = (("none", 0.0), ("constant from start", 0.5), ("constant from start", 0.9),
         ("constant from start", 16.0), ("constant from start", 47.0), ("constant from start", 60.0),
         ("constant from start", 600.0), ("ramp", 47.0), ("jump at 300 s", 47.0))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=100)
    ap.add_argument("--out", default="results/minoffset_baseline")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    lib = load_certify()
    rows = []
    for profile, size in CELLS:
        agg = {r: dict(served=0, unsafe=0, served_legit=0, runs_with_unsafe=0, age=[]) for r in RULES}
        legit = 0
        for k in range(args.runs):
            seed = 7_000_000 + k   # same seeds in every cell
            res = one_run(lib, profile, size, seed)
            legit += res["legit"]
            for r in RULES:
                a = agg[r]
                a["served"] += res[r]["served"]
                a["unsafe"] += res[r]["unsafe"]
                a["served_legit"] += res[r]["served_legit"]
                a["runs_with_unsafe"] += res[r]["unsafe"] > 0
                if res[r]["mean_true_age"] == res[r]["mean_true_age"]:
                    a["age"].append(res[r]["mean_true_age"])
        for r in RULES:
            a = agg[r]
            rows.append(dict(delay=profile, size_s=size, rule=r, runs=args.runs, requests=args.runs * REQUESTS,
                             legit=legit, served=a["served"], unsafe_starts=a["unsafe"],
                             runs_with_unsafe=a["runs_with_unsafe"], legit_served=a["served_legit"],
                             mean_true_age_s=round(sum(a["age"]) / len(a["age"]), 2) if a["age"] else ""))
        print(profile, size, "done", flush=True)
    with open(out / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("wrote", out / "summary.csv")


if __name__ == "__main__":
    main()
