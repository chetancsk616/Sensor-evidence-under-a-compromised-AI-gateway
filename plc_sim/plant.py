"""Iteration 2 simulation: does a model-validity trust region matter for configuration checking?

Plant (truth): tank with square-root outflow, first-order actuator with rate limit and saturation, transport delay.
Controller: PI on level with clamp. Configuration theta = (setpoint r, Kp, Ki).
Predictor (EPPIPS-style): linear ARX model identified by least squares from small-signal data near the baseline,
run in closed loop with the same PI code. Everything is a numerical model; nothing here is measured on a plant.
"""
from __future__ import annotations
import numpy as np

A, C, QMAX = 2.0, 0.6, 1.2          # area m2, outflow coeff (q=C*sqrt(h)), max inflow m3/min-scale units
TAU_A, RATE, DELAY = 4.0, 0.08, 3.0  # actuator lag s, actuator rate limit 1/s, transport delay s
DT = 0.2
HMIN, HMAX = 0.2, 1.9
TH0 = np.array([1.0, 2.0, 0.20])    # baseline r, Kp, Ki
LO = np.array([0.5, 0.5, 0.02])
HI = np.array([1.7, 12.0, 3.0])
SPAN = HI - LO
T_END = 700.0
STEPS = int(T_END / DT)
T_DIST = 350.0
D_OUT = 0.25                         # outflow demand step (fraction of nominal outflow)
NDEL = int(DELAY / DT)


def norm_dist(th, th0=TH0):
    return np.max(np.abs((np.atleast_2d(th) - th0) / SPAN), axis=1)


def simulate_true(th, h0=None, i0=None, steps=STEPS, t0=0.0, extra=None):
    """Closed loop on the true plant for many configurations at once. th: (N,3). Returns peak, trough, final state."""
    th = np.atleast_2d(th).astype(float)
    n = len(th)
    r, kp, ki = th[:, 0], th[:, 1], th[:, 2]
    qnom = C * np.sqrt(TH0[0])
    h = np.full(n, TH0[0]) if h0 is None else h0.copy()
    u = np.full(n, qnom / QMAX)
    integ = np.full(n, qnom / QMAX) if i0 is None else i0.copy()
    buf = np.tile(u, (NDEL + 1, 1))
    peak, trough = h.copy(), h.copy()
    ptr = 0
    for k in range(steps):
        t = t0 + k * DT
        e = r - h
        integ = np.clip(integ + ki * 0.01 * e * DT, -1, 2)
        uc = np.clip(kp * 0.1 * e + integ, 0.0, 1.0)
        du = np.clip((uc - u) / TAU_A, -RATE, RATE)
        u = u + du * DT
        buf[ptr] = u
        ptr = (ptr + 1) % (NDEL + 1)
        ud = buf[ptr]
        dem = 1.0 + (D_OUT if t >= T_DIST else 0.0)
        h = np.maximum(h + DT * (QMAX * ud - dem * C * np.sqrt(np.maximum(h, 1e-6))) / A, 0.0)
        peak = np.maximum(peak, h)
        trough = np.minimum(trough, h)
    return peak, trough, h, integ, u


TS = 1.0                      # predictor sample time (s)
DEC = int(TS / DT)
NK = int(round(DELAY / TS))   # input delay in predictor samples
PSTEPS = int(T_END / TS)


def identify_arx(seed=0):
    """Small-signal ARX fit near the baseline at TS=1 s: y[k] = a1 y[k-1] + a2 y[k-2] + b1 du[k-NK] + b2 du[k-NK-1]."""
    rng = np.random.default_rng(seed)
    n = 9000
    uex = rng.choice([-0.03, 0.03], size=n // 15).repeat(15)
    u0 = C * np.sqrt(TH0[0]) / QMAX
    h = TH0[0]; uu = u0
    buf = [u0] * (NDEL + 1)
    ys, us = [], []
    for k in range(n):
        uc = np.clip(u0 + uex[k], 0, 1)
        uu = uu + np.clip((uc - uu) / TAU_A, -RATE, RATE) * DT
        buf.append(uu); ud = buf.pop(0)
        h = h + DT * (QMAX * ud - C * np.sqrt(max(h, 1e-6))) / A
        if k % DEC == 0:
            ys.append(h - TH0[0]); us.append(uc - u0)
    ys, us = np.array(ys), np.array(us)
    m = NK + 2
    N = len(ys)
    Y = ys[m:]
    X = np.column_stack([ys[m - 1:N - 1], ys[m - 2:N - 2], us[m - NK:N - NK], us[m - NK - 1:N - NK - 1]])
    coef = np.linalg.solve(X.T @ X + 1e-8 * np.eye(4), X.T @ Y)
    return coef


COEF = identify_arx()
U_DIST = -D_OUT * C * np.sqrt(TH0[0]) / QMAX


def simulate_pred(th):
    """The predictor: identified linear ARX plant (no saturation, no rate limit, no square root), same PI code with clamp."""
    th = np.atleast_2d(th).astype(float)
    n = len(th)
    r, kp, ki = th[:, 0], th[:, 1], th[:, 2]
    a1, a2, b1, b2 = COEF
    u0 = C * np.sqrt(TH0[0]) / QMAX
    y1 = np.zeros(n); y2 = np.zeros(n)
    ring = np.zeros((NK + 2, n))
    integ = np.full(n, u0)
    peak = np.full(n, TH0[0]); trough = np.full(n, TH0[0])
    for k in range(PSTEPS):
        t = k * TS
        h = TH0[0] + y1
        e = r - h
        integ = np.clip(integ + ki * 0.01 * e * TS, -1, 2)
        uc = np.clip(kp * 0.1 * e + integ, 0.0, 1.0)
        ring[k % (NK + 2)] = uc - u0
        du_a = ring[(k - NK) % (NK + 2)] if k >= NK else 0.0
        du_b = ring[(k - NK - 1) % (NK + 2)] if k >= NK + 1 else 0.0
        dist = U_DIST if t >= T_DIST else 0.0
        y_new = a1 * y1 + a2 * y2 + b1 * (du_a + dist) + b2 * (du_b + dist)
        y2, y1 = y1, y_new
        hh = TH0[0] + y1
        peak = np.maximum(peak, hh); trough = np.minimum(trough, hh)
    return peak, trough


if __name__ == "__main__":
    print("ARX coef", COEF)
    pk, tr, *_ = simulate_true(TH0)
    pp, pt = simulate_pred(TH0)
    print("baseline true peak/trough", pk, tr, "pred", pp, pt)
