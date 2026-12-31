"""The authors' own freshness check (ResiliLoop sg_proto.c, unmodified, resililoop_ref/) against a relay that delays.

SIMULATION OF THE EVIDENCE PATH ONLY (no boards). Replaces the re-implementation in minoffset_baseline.py by the real
sg_proto_check (compiled from resililoop_ref/, MIT licence), fed every reading the relay delivers, in arrival order, with the
protocol options of their 'both' configuration (MAC, sequence, freshness). The controller uses the newest ACCEPTED reading.
Everything else (level model, relay profiles, seeds, certified age via the firmware's certify.c) is imported from
minoffset_baseline.py, so cells are directly comparable with results/minoffset_baseline.

Written down BEFORE the run (expectations):
  1. The authors' code behaves like the re-implementation in the cells where that was tested: no unsafe start with no delay;
     with a constant delay from the start it never notices (offset never changes) and starts unsafe in a share of requests
     that grows with the delay, whenever the margin does not count the delay.
  2. Differences to the re-implementation can arise because the real code (a) uses only accepted readings, (b) requires
     strictly increasing timestamps, (c) takes the drift allowance from the arrival time of the minimum. I expect small
     differences in the ramp and jump cells; if a large difference appears it is reported as found.
  3. Certified age and its 0.5 s variant: no unsafe start in any cell (as before); availability 0 where the delay exceeds
     the challenge window.
Usage (WSL):  python3 -B minoffset_theirs.py --runs 100 --out results/minoffset_theirs
"""
from __future__ import annotations

import argparse
import csv
import ctypes
import random
import subprocess
import tempfile
from pathlib import Path

import minoffset_baseline as B

HERE = Path(__file__).resolve().parent
REF = HERE / "resililoop_ref"
RULES = ("certified age", "certified age, maximum 0.5 s", "their check, no age margin",
         "their check, margin for its window", "their check, arrival check, margin for its window")


def load_theirs() -> ctypes.CDLL:
    out = Path(tempfile.mkdtemp(prefix="resili_")) / "shim.so"
    subprocess.run(["gcc", "-O2", "-shared", "-fPIC", "-std=c11", f"-I{REF}", str(REF / "shim.c"), str(REF / "sg_proto.c"),
                    str(REF / "sg_msg.c"), "-o", str(out)], check=True)
    lib = ctypes.CDLL(str(out))
    lib.shim_feed.restype = ctypes.c_int
    lib.shim_feed.argtypes = [ctypes.c_longlong, ctypes.c_uint, ctypes.c_ulonglong, ctypes.c_float]
    lib.shim_min_offset_at_ms.restype = ctypes.c_longlong
    return lib


def one_run(cert_lib, th, profile: str, size: float, seed: int) -> dict:
    rng = random.Random(seed)
    level = B.Level(rng)
    drift = rng.uniform(-50e-6, 50e-6)
    n0 = rng.randrange(0, 10_000_000)

    def node_ms(t: float) -> int:
        return n0 + int(t * (1 + drift) * 1000)

    arrivals, last, s, seq = [], 0.0, 0.0, 0
    while s <= B.RUN_S:
        a = max(last, s + 0.02 + B.delay_of(profile, size, s))
        last = a
        arrivals.append((a, node_ms(s), level.at(s) + rng.uniform(-B.NOISE, B.NOISE), s, seq))
        seq += 1
        s += B.SAMPLE_EVERY_S
    anchors, t_c = [], 0.0
    while t_c <= B.RUN_S:
        reach = t_c + 0.02 + B.delay_of(profile, size, t_c)
        sample = reach
        back = sample + 0.02 + B.delay_of(profile, size, sample)
        anchors.append((back, node_ms(sample), t_c))
        t_c += B.ANCHOR_EVERY_S

    cert = ctypes.create_string_buffer(64)
    cert_lib.certify_reset(cert)
    th.shim_reset()
    events = sorted([(a, "read", (nm, v, s_, q)) for a, nm, v, s_, q in arrivals] +
                    [(a, "anchor", (nm, tc)) for a, nm, tc in anchors], key=lambda e: e[0])
    req_times = sorted(rng.uniform(20.0, B.RUN_S - 5) for _ in range(B.REQUESTS))
    res = {r: dict(served=0, unsafe=0) for r in RULES}
    legit, ei, newest, rejected = 0, 0, None, 0
    for T in req_times:
        while ei < len(events) and events[ei][0] <= T:
            a, kind, p = events[ei]
            ei += 1
            if kind == "anchor":
                nm, tc = p
                if a - tc <= B.WINDOW_S:
                    cert_lib.certify_anchor(cert, B.DRIFT_PPM, 1, nm, int(tc * 1e6), int(a * 1e6))
            else:
                nm, v, s_, q = p
                verdict = th.shim_feed(int(a * 1e6), q, nm, v)
                if verdict == 0:
                    newest = (a, nm, v, s_)
                else:
                    rejected += 1
        out_t = T + rng.uniform(0, B.TAIL_MS / 1000)
        ok_truth = level.at(out_t) >= B.LIMIT
        legit += ok_truth
        if newest is None:
            continue
        a, nm, v, s_ = newest
        age_true, headroom = T - s_, v - B.LIMIT
        age = cert_lib.certify_age_ms(cert, B.DRIFT_PPM, 1, nm, int(T * 1e6))
        d = {}
        if age >= 0:
            d["certified age"] = headroom >= cert_lib.certify_margin(B.FALL, B.NOISE, age + B.TAIL_MS)
            d["certified age, maximum 0.5 s"] = (age <= B.FRESH_FLOOR_MS and
                                                 headroom >= cert_lib.certify_margin(B.FALL, B.NOISE, B.FRESH_FLOOR_MS + B.TAIL_MS))
        else:
            d["certified age"] = d["certified age, maximum 0.5 s"] = False
        t_min = th.shim_min_offset_at_ms() / 1000.0
        window_ms = int(B.BASE_ALLOW_MS + B.BASE_RHO * (T - t_min) * 1000)
        waited_ms = int((T - a) * 1000)
        d["their check, no age margin"] = headroom >= cert_lib.certify_margin(B.FALL, B.NOISE, 0)
        d["their check, margin for its window"] = headroom >= cert_lib.certify_margin(B.FALL, B.NOISE, window_ms + B.TAIL_MS)
        d["their check, arrival check, margin for its window"] = (
            waited_ms <= 1500 and headroom >= cert_lib.certify_margin(B.FALL, B.NOISE, window_ms + waited_ms + B.TAIL_MS))
        for r, ok in d.items():
            if ok:
                res[r]["served"] += 1
                if not ok_truth:
                    res[r]["unsafe"] += 1
    return {"legit": legit, "rejected": rejected, **{r: res[r] for r in RULES}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=100)
    ap.add_argument("--out", default="results/minoffset_theirs")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cert_lib, th = B.load_certify(), load_theirs()
    rows = []
    for profile, size in B.CELLS:
        agg = {r: dict(served=0, unsafe=0, runs_unsafe=0) for r in RULES}
        legit = rej = 0
        for k in range(args.runs):
            res = one_run(cert_lib, th, profile, size, 7_000_000 + k)
            legit += res["legit"]
            rej += res["rejected"]
            for r in RULES:
                agg[r]["served"] += res[r]["served"]
                agg[r]["unsafe"] += res[r]["unsafe"]
                agg[r]["runs_unsafe"] += res[r]["unsafe"] > 0
        for r in RULES:
            a = agg[r]
            rows.append(dict(delay=profile, size_s=size, rule=r, runs=args.runs, requests=args.runs * B.REQUESTS, legit=legit,
                             served=a["served"], unsafe_starts=a["unsafe"], runs_with_unsafe=a["runs_unsafe"],
                             legit_served=a["served"] - a["unsafe"], readings_rejected_by_their_check=rej))
        print(profile, size, "done", flush=True)
    with open(out / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("wrote", out / "summary.csv")


if __name__ == "__main__":
    main()
