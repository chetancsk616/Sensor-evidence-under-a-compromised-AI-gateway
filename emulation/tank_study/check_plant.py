"""Checks of the plant against hand calculations."""
import math, tank_study as t

class W:
    x = 0.0
    def now(self): return self.x

def tank(d, level):
    t.Tank.d_mm = d
    w = W(); p = t.Tank(w, __import__("random").Random(0), lambda v: None); p.level = level
    return w, p

assert abs(t.COUNTS_PER_M - 13650) < 1e-9
assert abs(t.PUMP - 7.58) < 0.01 and abs(t.INLET - 91.0) < 0.01
for d, want in ((8, 42), (10, 61), (14, 113)):
    assert abs(t.max_fall(d) - want) < 0.6, (d, t.max_fall(d))
assert math.pi*0.004**2*math.sqrt(2*9.81*0.3)/0.03*13650 + t.PUMP <= t.TOLD   # worst case, Cd = 1
w, p = tank(8, 3000); p.dose_until = 100; w.x = 1.0
drop = 3000 - p.now_level(); assert abs(drop - (t.drain_rate(8, 3000) + t.PUMP)) < 0.3, drop
w, p = tank(14, 901); p.dose_until = 1000; w.x = 5.0; a = p.now_level(); w.x = 15.0; assert p.now_level() > a  # refill beats the worst outflow
w, p = tank(8, 3000); w.x = 0.05
assert p.inlet is False   # no refill between the switches
w, p = tank(14, 2500); w.x = 600.0; lo = p.now_level(); assert lo > 0
w, p = tank(8, 3000); p.start_dose(); assert p.dose_until == t.DOSE_S
print("plant checks passed")
