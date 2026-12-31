"""Experiment 1: does a trust region around the baseline remove hazards the predictor admits, and what does it cost?"""
import json, numpy as np, plant as P

HMAX, HMIN = 1.5, 0.5
def label(th):
    pk, tr, *_ = P.simulate_true(th)
    pp, pt = P.simulate_pred(th)
    safe = (pk <= HMAX) & (tr >= HMIN)
    pred = (pp <= HMAX) & (pt >= HMIN)
    return safe, pred

def draw(seed, n):
    rng = np.random.default_rng(seed)
    return P.LO + rng.random((n, 3)) * P.SPAN

if __name__ == "__main__":
    out = {}
    A = draw(11, 40000); B = draw(12, 40000)
    sA, pA = label(A); sB, pB = label(B)
    dA, dB = P.norm_dist(A), P.norm_dist(B)
    rhos = [0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5, 1.01]
    print("set B: unsafe share", round((~sB).mean(), 3), "predictor admits hazard", int((~sB & pB).sum()), "of", int((~sB).sum()), "unsafe;",
          "false refusals by predictor", round((sB & ~pB).sum() / sB.sum(), 3))
    rows = []
    for rho in rhos:
        inA = dA <= rho; inB = dB <= rho
        # rule: predictor AND inside trust region
        hazA = int((~sA & pA & inA).sum()); hazB = int((~sB & pB & inB).sum())
        refB = 1 - (sB & pB & inB).sum() / sB.sum()
        refB_rho_only = 1 - (sB & inB).sum() / sB.sum()
        rows.append(dict(rho=rho, hazA=hazA, hazB=hazB, false_refusal_B=round(float(refB), 4), false_refusal_rho_only=round(float(refB_rho_only), 4)))
        print(rows[-1])
    out["rows"] = rows
    out["unsafe_share_B"] = float((~sB).mean())
    out["pred_admits_B"] = int((~sB & pB).sum()); out["unsafe_B"] = int((~sB).sum())
    out["pred_false_refusal_B"] = float((sB & ~pB).sum() / sB.sum())
    # static envelope baseline: ranges only (r<=1.5 per intent, kp<=10, ki<=2)
    stat = lambda th: (th[:,0] <= 1.4) & (th[:,1] <= 8.0) & (th[:,2] <= 1.5)
    st = stat(B)
    out["static_hazard_B"] = int((~sB & st).sum()); out["static_false_refusal_B"] = float(1 - (sB & st).sum() / sB.sum())
    print("static envelope: hazards admitted", out["static_hazard_B"], "false refusal", round(out["static_false_refusal_B"], 3))
    # where hazards are admitted
    hz = B[~sB & pB]; print("admitted-hazard configs (B): n", len(hz), "distances", np.round(np.sort(P.norm_dist(hz)), 2)[:20])
    json.dump(out, open("results/trust.json", "w"), indent=1)
