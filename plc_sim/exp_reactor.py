"""Iteration 3: falsification test on an exothermic CSTR (runaway nonlinearity). Same questions as exp_trust.py.
Plant: classic CSTR (Seborg-style parameters), jacket-temperature actuator Tc with lag. PI on reactor temperature.
Predictor: 2-input ARX (Tc, feed temperature) identified near the baseline, same PI code. Simulation only."""
import json, numpy as np

Q, V, CAF, TF0 = 100.0, 100.0, 1.0, 350.0
K0, ER, DH, RCP, UA = 7.2e10, 8750.0, 5e4, 239.0, 5e4
TC0, TAU_C = 300.0, 0.1
DT, TEND, TDIST, DTF = 0.01, 100.0, 40.0, 4.0     # minutes, feed-temperature step at 40 min
STEPS = int(TEND / DT)
TH0 = np.array([350.0, 8.0, 0.1]); LO = np.array([335.0, 0.5, 0.05]); HI = np.array([365.0, 15.0, 5.0]); SPAN = HI - LO
TMAX, TMIN = 375.0, 330.0
CA0 = 0.5


def rate(T):
    return K0 * np.exp(-ER / T)


def steady():
    T = 350.0; CA = 0.5
    # check balance at Tc0: adjust nothing, closed loop starts here; compute Tc that holds exactly
    r = rate(T) * CA
    tc = T - (Q / V * (TF0 - T) + DH / RCP * r) * V * RCP / UA
    return tc


TC_SS = steady()


def sim_true(th):
    th = np.atleast_2d(th).astype(float); n = len(th)
    sp, kp, ki = th[:, 0], th[:, 1], th[:, 2]
    T = np.full(n, 350.0); CA = np.full(n, CA0); Tc = np.full(n, TC_SS); integ = np.full(n, TC_SS)
    peak = T.copy(); trough = T.copy()
    for k in range(STEPS):
        t = k * DT
        e = sp - T
        integ = np.clip(integ + ki * e * DT, 250, 400)
        cmd = np.clip(integ + kp * e, 250, 350)
        Tc = Tc + (cmd - Tc) / TAU_C * DT
        tf = TF0 + (DTF if t >= TDIST else 0.0)
        r = rate(T) * CA
        dCA = Q / V * (CAF - CA) - r
        dT = Q / V * (tf - T) + DH / RCP * r + UA / (V * RCP) * (Tc - T)
        CA = np.maximum(CA + DT * dCA, 0.0); T = T + DT * dT
        T = np.minimum(T, 600.0)
        peak = np.maximum(peak, T); trough = np.minimum(trough, T)
    return peak, trough


TS = 0.1; DEC = int(TS / DT)


def identify(seed=0):
    rng = np.random.default_rng(seed)
    n = 40000
    ex_c = rng.choice([-1.5, 1.5], size=n // 100).repeat(100)
    ex_f = rng.choice([-1.0, 1.0], size=n // 130 + 1).repeat(130)[:n]
    T = 350.0; CA = 0.5; Tc = TC_SS
    ys, uc, uf = [], [], []
    for k in range(n):
        cmd = TC_SS + ex_c[k]
        Tc = Tc + (cmd - Tc) / TAU_C * DT
        tf = TF0 + ex_f[k]
        r = rate(T) * CA
        CA = CA + DT * (Q / V * (CAF - CA) - r)
        T = T + DT * (Q / V * (tf - T) + DH / RCP * r + UA / (V * RCP) * (Tc - T))
        if k % DEC == 0:
            ys.append(T - 350.0); uc.append(cmd - TC_SS); uf.append(tf - TF0)
    y, c, f = map(np.array, (ys, uc, uf))
    m = 3
    X = np.column_stack([y[m-1:-1], y[m-2:-2], c[m-1:-1], c[m-2:-2], f[m-1:-1], f[m-2:-2]])
    Y = y[m:]
    X = X[:len(Y)]
    return np.linalg.solve(X.T @ X + 1e-8 * np.eye(6), X.T @ Y)


COEF = identify()


def sim_pred(th):
    th = np.atleast_2d(th).astype(float); n = len(th)
    sp, kp, ki = th[:, 0], th[:, 1], th[:, 2]
    a1, a2, b1, b2, g1, g2 = COEF
    y1 = np.zeros(n); y2 = np.zeros(n); c1 = np.zeros(n); c2 = np.zeros(n)
    integ = np.full(n, TC_SS); peak = np.full(n, 350.0); trough = np.full(n, 350.0)
    f1 = f2 = 0.0
    for k in range(int(TEND / TS)):
        t = k * TS
        T = 350.0 + y1
        e = sp - T
        integ = np.clip(integ + ki * e * TS, 250, 400)
        cmd = np.clip(integ + kp * e, 250, 350)
        fnow = DTF if t >= TDIST else 0.0
        ynew = a1 * y1 + a2 * y2 + b1 * c1 + b2 * c2 + g1 * f1 + g2 * f2
        y2, y1 = y1, ynew
        c2, c1 = c1, cmd - TC_SS
        f2, f1 = f1, fnow
        Tn = 350.0 + y1
        peak = np.maximum(peak, Tn); trough = np.minimum(trough, Tn)
    return peak, trough


def ndist(th):
    return np.max(np.abs((np.atleast_2d(th) - TH0) / SPAN), axis=1)


def label(th):
    pk, tr = sim_true(th); pp, pt = sim_pred(th)
    return (pk <= TMAX) & (tr >= TMIN), (pp <= TMAX) & (pt >= TMIN), pk, pp


def draw(seed, n):
    return LO + np.random.default_rng(seed).random((n, 3)) * SPAN


if __name__ == "__main__":
    print("coef", np.round(COEF, 4), "Tc_ss", round(TC_SS, 2))
    pk, tr = sim_true(TH0); pp, pt = sim_pred(TH0)
    print("baseline true peak/trough", pk, tr, "pred", pp, pt)
    n = 12000
    A = draw(21, n); B = draw(22, n)
    sA, pA, pkA, ppA = label(A); sB, pB, pkB, ppB = label(B)
    dA, dB = ndist(A), ndist(B)
    out = dict(n=n, unsafe_share_B=float((~sB).mean()), pred_admits_B=int((~sB & pB).sum()), unsafe_B=int((~sB).sum()),
               pred_false_refusal_B=float((sB & ~pB).sum() / max(sB.sum(), 1)))
    print(out)
    st = (B[:, 0] <= 360) & (B[:, 1] <= 10) & (B[:, 2] <= 3.5)
    out["static_hazard_B"] = int((~sB & st).sum()); out["static_false_refusal_B"] = float(1 - (sB & st).sum() / max(sB.sum(), 1))
    print("static", out["static_hazard_B"], round(out["static_false_refusal_B"], 3))
    rows = []
    for rho in [0.1, 0.2, 0.3, 0.4, 0.5, 0.7, 1.01]:
        inA, inB = dA <= rho, dB <= rho
        rows.append(dict(rho=rho, hazA=int((~sA & pA & inA).sum()), hazB=int((~sB & pB & inB).sum()),
                         false_refusal_B=round(float(1 - (sB & pB & inB).sum() / max(sB.sum(), 1)), 4),
                         safe_share_inside=round(float(sB[inB].mean()), 3) if inB.any() else None))
        print(rows[-1])
    out["rows"] = rows
    hz = B[~sB & pB]
    out["admitted_hazard_dist_B"] = np.round(np.sort(ndist(hz)), 2).tolist()[:30]
    # adversarial search: hill-climb from the predictor-accepted configs with the highest true peak
    rng = np.random.default_rng(99)
    pool = A[pA]; pkp = pkA[pA]
    best = pool[np.argsort(-pkp)[:400]]
    found = []
    cur = best.copy()
    for rnd in range(6):
        cand = np.clip(cur[:, None, :] + rng.normal(0, 0.05, (len(cur), 6, 3)) * SPAN, LO, HI).reshape(-1, 3)
        s, p, pk_, pp_ = label(cand)
        adm = p
        score = np.where(adm, pk_, -1)
        idx = score.reshape(len(cur), 6).argmax(1)
        newc = cand.reshape(len(cur), 6, 3)[np.arange(len(cur)), idx]
        news = score.reshape(len(cur), 6)[np.arange(len(cur)), idx]
        cur = np.where((news > -1)[:, None], newc, cur)
        found.append(int(((~s) & p).sum()))
    sC, pC, pkC, ppC = label(cur)
    out["adv_admitted_hazards_per_round"] = found
    out["adv_final_admitted_hazards"] = int((~sC & pC).sum()); out["adv_final_n"] = len(cur)
    out["adv_final_dist_min"] = float(ndist(cur[~sC & pC]).min()) if (~sC & pC).any() else None
    print("adversarial", found, out["adv_final_admitted_hazards"], "of", len(cur), "min dist", out["adv_final_dist_min"])
    json.dump(out, open("results/reactor.json", "w"), indent=1)
