"""Iteration 4b: same ablation, but the nonlinear model's rate constant is re-matched to the true reaction rate at the baseline temperature."""
import json, numpy as np, exp_reactor as R

N = 6000
B = R.draw(22, N); d = R.ndist(B)
pk0, tr0 = R.sim_true(B); safe = (pk0 <= R.TMAX) & (tr0 >= R.TMIN)
base = dict(ER=R.ER, UA=R.UA, DH=R.DH, K0=R.K0)
rate_true_350 = R.K0 * np.exp(-R.ER / 350.0)
rng = np.random.default_rng(4)
rows = []
for dlt in (0.01, 0.03, 0.05):
    for rep in range(4):
        sg = rng.choice([-1, 1], size=3)
        er, ua, dh = R.ER * (1 + sg[0] * dlt), R.UA * (1 + sg[1] * dlt), R.DH * (1 + sg[2] * dlt)
        k0 = rate_true_350 * np.exp(er / 350.0)          # match the rate at 350 K
        R.ER, R.UA, R.DH, R.K0 = er, ua, dh, k0
        pk, tr = R.sim_true(B)
        R.ER, R.UA, R.DH, R.K0 = base["ER"], base["UA"], base["DH"], base["K0"]
        adm = (pk <= R.TMAX) & (tr >= R.TMIN)
        row = dict(error=f"{int(dlt*100)}%", draw=rep + 1, hazards_admitted=int((~safe & adm).sum()), of_unsafe=int((~safe).sum()),
                   false_refusal=round(float(1 - (safe & adm).sum() / safe.sum()), 3), hazards_with_rho02=int((~safe & adm & (d <= 0.2)).sum()),
                   hazards_with_rho03=int((~safe & adm & (d <= 0.3)).sum()))
        rows.append(row); print(row)
json.dump(rows, open("results/nl_calibrated.json", "w"), indent=1)
