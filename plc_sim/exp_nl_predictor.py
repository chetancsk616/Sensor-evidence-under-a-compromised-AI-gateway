"""Iteration 4: does a nonlinear (first-principles) predictor with imperfect parameters remove the need for a trust region?"""
import json, itertools, numpy as np, exp_reactor as R

N = 6000
B = R.draw(22, N)
d = R.ndist(B)
true_pk, true_tr = R.sim_true(B)
safe = (true_pk <= R.TMAX) & (true_tr >= R.TMIN)
print("unsafe share", round((~safe).mean(), 3), "n unsafe", int((~safe).sum()))
base = dict(ER=R.ER, UA=R.UA, DH=R.DH, K0=R.K0)


def predict(scale):
    for k, v in base.items():
        setattr(R, k, v * scale.get(k, 1.0))
    try:
        return R.sim_true(B)
    finally:
        for k, v in base.items():
            setattr(R, k, v)


rows = []
rng = np.random.default_rng(3)
cases = [("exact model", {})]
for dlt in (0.01, 0.03, 0.05):
    for rep in range(3):
        sg = rng.choice([-1, 1], size=3)
        cases.append((f"params off by {int(dlt*100)}% (draw {rep+1})", dict(ER=1 + sg[0]*dlt, UA=1 + sg[1]*dlt, DH=1 + sg[2]*dlt)))
for name, sc in cases:
    pk, tr = predict(sc)
    for m in (0.0, 5.0):
        adm = (pk <= R.TMAX - m) & (tr >= R.TMIN)
        row = dict(model=name, margin_K=m, hazards_admitted=int((~safe & adm).sum()), of_unsafe=int((~safe).sum()),
                   false_refusal=round(float(1 - (safe & adm).sum() / safe.sum()), 4),
                   hazards_with_rho02=int((~safe & adm & (d <= 0.2)).sum()))
        rows.append(row); print(row)
# linear reference on the same configs
pp, pt = R.sim_pred(B)
adm = (pp <= R.TMAX) & (pt >= R.TMIN)
lin = dict(hazards_admitted=int((~safe & adm).sum()), of_unsafe=int((~safe).sum()))
print("linear ARX", lin)
json.dump(dict(rows=rows, linear=lin, n=N), open("results/nl_predictor.json", "w"), indent=1)
