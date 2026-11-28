# Certified evidence age and a safety margin: design and test plan

Written 2026-11-28, after a pilot of 112 simulated runs (4 per cell) and before the full runs. Changes
after the first full results go under "Amendments". Survey and gaps: `paper_v2/control_survey.md`.

## Problem
A pump may start only while a tank level is at least a limit. The authority sees the level through
readings that a hostile relay can hold, replay or reorder, and either board can restart. A condition on
the reading says nothing about the level when the output rises unless the reading's age is bounded.

## Method (`certify.c`)
An **anchor** is a reading signed over a challenge the authority issued at t_c, arriving at T_h. It was
taken after t_c, so its age on arrival is at most D_h = ceil(T_h - t_c). With o = arrival time - node
time (ms) and rho the largest drift between the clocks, a reading k of the same node boot checked at
T_k has age below

    B0 = D_h + (o_k - o_h) + 2 ms;    bound = B0 + rho (T_k - t_c) + rho B0 / (1 - rho)   (rounded up)

The anchor giving the smallest bound is kept, in memory only. Without an anchor of the reading's node
boot there is no bound and the request is refused (`NO_BOUND`).

**Guard.** With the level falling no faster than v, a reading differing from the level by at most e, and
at most L from the check to the output, the request is refused (`MARGIN`) unless
reading - limit >= e + ceil(v (bound + L)). Then the level is at least the limit when the output rises.

**Assumptions.** Authority, node, operator and keys trusted; node samples after receiving the challenge
it signs; |drift| <= rho; fall rate <= v; reading error <= e; check-to-output time <= L. Nothing is
assumed about delays, order, traffic, or restarts.

## Experiment (`tank.py`)
Level in sensor counts, limit 2000, refilled to 3600; falls at a rate changing every 1 to 6 s, at the
maximum 35% of the time, never above v = 100 /s. Reading error 20 counts in simulation, measured on the
boards. rho = 100 ppm, L = 100 ms, challenge window 2 s, anchor every 30 s (counter modes) or after
`NO_BOUND`.

Configurations: stored counter; counter with a fixed margin sized for 2 s; counter with the screen of
the detector study (model CF2 repeat 5); counter with certified age; challenge per command; challenge
with a fixed margin; challenge with certified age.

Relays: honest; slow (half the readings held, mean 1.5 s); hostile (half the cycles: reading saved while
high, used when low, up to 30 s later, 1.9 s under challenges, sometimes after restarting a board);
hostile from start (every message held 3 to 15 s).

Measures: pump starts below the limit, counted from the level the experiment imposes at the reply;
requests served among those delivered while the level was at least 600 above the limit; challenges per
request.

## Expected before running
1. Certified age: no start below the limit under any relay, in simulation and on the boards.
2. Counter and screen: starts below the limit under hostile relays; the screen most under "hostile from
   start". Fixed margin: safe with challenges, not with counters under hostile relays.
3. Certified age with a counter serves nearly all good requests under honest and slow relays with far
   fewer challenges than one per command; under "hostile from start" it serves few, because stale
   readings cannot justify an action.
4. With the level falling faster than assumed (true 200, assumed 100) certified age also starts below
   the limit: the guarantee is only as good as the rate bound.

Runs: simulation 100 runs of 80 requests per cell for (v true, v assumed) = (100, 100), (200, 100),
(200, 200), (50, 50), with the same plant and relay seeds across configurations. Boards: 1 run of 60
requests per cell at (100, 100).

## Amendments
1. 2026-11-28, before the first full results. The first full simulation command was mis-quoted and
   produced no runs; it was rerun from `run_sim.sh` unchanged.
2. 2026-11-28, during the board runs. A first attempt stopped in calibration on one lost serial line;
   a reading is now asked again. A second attempt stopped after 19 completed runs, none of which had
   seen a link fault: one damaged reply restarted a whole run, and four faults in a row ended the
   program. From run 20, a lost reply to any command other than a request to actuate is asked again;
   for a lost reply to a request, and as a check on every reply, the actuator wire decides whether the
   pump started. The sensor was calibrated again on resuming (noise bound 26 counts; 35 before; both
   above the largest error seen in either calibration, 24). Decision logic and relays unchanged.

