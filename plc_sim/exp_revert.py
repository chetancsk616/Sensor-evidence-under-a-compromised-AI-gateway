"""Experiment 2: does reverting an accepted configuration to the certified one on lease expiry cause violations, and does a bumpless revert help?"""
import json, numpy as np, plant as P
from exp_trust import label, draw, HMAX, HMIN

RAMP = 0.004   # setpoint ramp m/s for the bumpless revert


def run(th, ts, mode):
    """th (N,3) accepted configs; ts (N,) revert time; mode: none | naive | bumpless. Returns peak, trough after ts."""
    th = th.astype(float); n = len(th)
    r, kp, ki = th[:, 0].copy(), th[:, 1].copy(), th[:, 2].copy()
    qnom = P.C * np.sqrt(P.TH0[0])
    h = np.full(n, P.TH0[0]); u = np.full(n, qnom / P.QMAX); integ = u.copy()
    buf = np.tile(u, (P.NDEL + 1, 1)); ptr = 0
    peak = np.full(n, -1e9); trough = np.full(n, 1e9)
    rtar = P.TH0[0]
    reverted = np.zeros(n, bool)
    for k in range(P.STEPS):
        t = k * P.DT
        sw = (t >= ts) & ~reverted
        if mode != "none" and sw.any():
            kp[sw], ki[sw] = P.TH0[1], P.TH0[2]
            if mode == "naive":
                r[sw] = rtar
            else:
                # integrator re-initialised so the controller output does not jump when gains change
                e = r - h
                integ[sw] = (np.clip(kp_old[sw] * 0.1 * e[sw] + integ[sw], 0, 1) - kp[sw] * 0.1 * e[sw])
            reverted |= sw
        if mode == "bumpless":
            rev = reverted & (r != rtar)
            r[rev] = np.where(np.abs(r[rev] - rtar) <= RAMP * P.DT, rtar, r[rev] - np.sign(r[rev] - rtar) * RAMP * P.DT)
        kp_old = kp.copy()
        e = r - h
        integ = np.clip(integ + ki * 0.01 * e * P.DT, -1, 2)
        uc = np.clip(kp * 0.1 * e + integ, 0, 1)
        u = u + np.clip((uc - u) / P.TAU_A, -P.RATE, P.RATE) * P.DT
        buf[ptr] = u; ptr = (ptr + 1) % (P.NDEL + 1); ud = buf[ptr]
        dem = 1.0 + (P.D_OUT if t >= P.T_DIST else 0.0)
        h = np.maximum(h + P.DT * (P.QMAX * ud - dem * P.C * np.sqrt(np.maximum(h, 1e-6))) / P.A, 0)
        after = t >= ts
        peak = np.where(after, np.maximum(peak, h), peak); trough = np.where(after, np.minimum(trough, h), trough)
    return peak, trough


if __name__ == "__main__":
    B = draw(12, 40000)
    safe, pred = label(B)
    d = P.norm_dist(B)
    acc = B[pred & safe & (d <= 0.35)]
    rng = np.random.default_rng(5)
    acc = acc[rng.permutation(len(acc))[:4000]]
    # lease expiries: before the demand step, and after it (the process is then under a changed load)
    ts = rng.uniform(60, 600, len(acc))
    res = {}
    for mode in ("none", "naive", "bumpless"):
        pk, tr = run(acc, ts, mode)
        bad = (pk > HMAX) | (tr < HMIN)
        res[mode] = dict(n=len(acc), violations=int(bad.sum()), share=float(bad.mean()))
        print(mode, res[mode])
    # also: expiry while the level is far from the baseline setpoint (the largest-risk case)
    far = np.abs(acc[:, 0] - P.TH0[0]) > 0.3
    for mode in ("naive", "bumpless"):
        pk, tr = run(acc[far], ts[far], mode)
        bad = (pk > HMAX) | (tr < HMIN)
        res[mode + "_far_setpoint"] = dict(n=int(far.sum()), violations=int(bad.sum()))
        print(mode, "far setpoint", res[mode + "_far_setpoint"])
    json.dump(res, open("results/revert.json", "w"), indent=1)
