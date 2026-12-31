"""Iteration 3b: lease-expiry revert on the reactor (abrupt vs bumpless), accepted configurations only."""
import json, numpy as np, exp_reactor as R

RAMP = 0.5  # K/min setpoint ramp for the bumpless revert


def run(th, ts, mode):
    n = len(th); sp, kp, ki = th[:, 0].copy(), th[:, 1].copy(), th[:, 2].copy()
    T = np.full(n, 350.0); CA = np.full(n, R.CA0); Tc = np.full(n, R.TC_SS); integ = np.full(n, R.TC_SS)
    peak = np.full(n, -1e9); trough = np.full(n, 1e9); rev = np.zeros(n, bool)
    for k in range(R.STEPS):
        t = k * R.DT
        sw = (t >= ts) & ~rev
        if mode != "none" and sw.any():
            kp_old = kp[sw].copy()
            kp[sw], ki[sw] = R.TH0[1], R.TH0[2]
            if mode in ("naive","integ_only"):
                sp[sw] = R.TH0[0] if mode == "naive" else sp[sw]
            if mode in ("bumpless","integ_only"):
                e = sp[sw] - T[sw]
                integ[sw] = integ[sw] + kp_old * e - kp[sw] * e   # keep the controller output continuous
            rev |= sw
        if mode in ("bumpless","ramp_only"):
            m = rev & (sp != R.TH0[0])
            step = RAMP * R.DT / 60.0 * 60.0 / 60.0  # RAMP is K/min and DT is in minutes
            step = RAMP * R.DT
            sp[m] = np.where(np.abs(sp[m] - R.TH0[0]) <= step, R.TH0[0], sp[m] - np.sign(sp[m] - R.TH0[0]) * step)
        e = sp - T
        integ = np.clip(integ + ki * e * R.DT, 250, 400)
        cmd = np.clip(integ + kp * e, 250, 350)
        Tc = Tc + (cmd - Tc) / R.TAU_C * R.DT
        tf = R.TF0 + (R.DTF if t >= R.TDIST else 0.0)
        r = R.rate(T) * CA
        CA = np.maximum(CA + R.DT * (R.Q / R.V * (R.CAF - CA) - r), 0)
        T = np.minimum(T + R.DT * (R.Q / R.V * (tf - T) + R.DH / R.RCP * r + R.UA / (R.V * R.RCP) * (Tc - T)), 600)
        after = t >= ts
        peak = np.where(after, np.maximum(peak, T), peak); trough = np.where(after, np.minimum(trough, T), trough)
    return peak, trough


if __name__ == "__main__":
    B = R.draw(22, 12000)
    s, p, *_ = R.label(B)
    d = R.ndist(B)
    rng = np.random.default_rng(7)
    out = {}
    for name, sel in (("accepted_safe_within_0.3", s & p & (d <= 0.3)), ("accepted_safe_beyond_0.3", s & p & (d > 0.3))):
        acc = B[sel]; acc = acc[rng.permutation(len(acc))[:1500]]
        ts = rng.uniform(20, 80, len(acc))
        res = {}
        pr = {m: run(acc, ts, m) for m in ("none", "naive", "bumpless")}
        bad = {m: (pk > R.TMAX) | (tr < R.TMIN) for m, (pk, tr) in pr.items()}
        res = dict(n=len(acc), none=int(bad["none"].sum()), naive=int(bad["naive"].sum()), bumpless=int(bad["bumpless"].sum()),
                   naive_caused=int((bad["naive"] & ~bad["none"]).sum()), bumpless_caused=int((bad["bumpless"] & ~bad["none"]).sum()))
        out[name] = res; print(name, res)
    json.dump(out, open("results/reactor_revert.json", "w"), indent=1)
