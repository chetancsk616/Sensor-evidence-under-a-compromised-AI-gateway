# Water tank study: plan and predictions (frozen after pilot runs; no confirmatory run yet)

Written 2026-12-23. This is a SIMULATION. No physical tank, pump or sensor exists.

## Question
Does the occasional-challenge age guard still protect a closed loop when the rate bound comes from tank physics,
and what happens when the real tank breaks that bound?

## Tank model (kept separate from the guard code)
| Item | Value |
|---|---|
| Tank area A, full height H | 0.03 m2, 0.30 m |
| Scale | 0..4095 counts = 0..0.30 m (13,650 counts/m) |
| Drain | round hole, flow Cd * a * sqrt(2 g h); normal d = 8 mm, Cd = 0.62 |
| Transfer pump (guarded action) | 1.0 L/min; each accepted request starts one 5 s dose |
| Refill | 12 L/min inlet: on below 900 counts, off above 3900; local, not through the gateway |
| Sensor | uniform error, at most 21 counts |
| Lowest safe level | 2000 counts (about 147 mm) at the start of a dose |
| Legitimate request | delivered while the level is at least 2600 counts |

## Rate bound given to the guard
Worst case at full height with Cd = 1: drain 55.5 + pump 7.6 = 63.1 counts/s. **Told bound: 64 counts/s.**
Other settings: error 21 counts, drift 100 ppm, check-to-output 100 ms, challenge window 2 s.

## Cases
| Drain | Highest real fall (Cd 0.62) | Bound |
|---|---|---|
| 8 mm (normal) | 42 counts/s | holds |
| 10 mm (wear) | 61 counts/s | holds, barely |
| 14 mm (fault) | 113 counts/s | broken, 1.8 times |

Guards: (P) occasional-challenge age guard; (C) counters only; (F) challenge every command, fixed margin;
(M) counters with 0.5 s maximum age. Relays: honest, slow, hostile (stockpiling), delay-all, as on the bench.
100 runs of 80 requests per cell: 4 guards x 4 relays x 3 drains = 4,800 runs, plus the searched adversary
against P at 8 mm (300 confirmation runs).
Unit of analysis: the run. An unsafe run has at least one dose started below 2000 counts.

## Predictions
- H1: with the 8 or 10 mm drain, P, F and M have no unsafe run. (For P this follows from Proposition 2,
  so it tests the implementation and does not prove safety of a real tank.)
- H2: C has at least 95 of 100 unsafe runs under the hostile relay at 8 mm.
- H3: at 14 mm, P has at least one unsafe run under the hostile relay.
- H4: at 14 mm, F has fewer unsafe runs than P.
- H5: at 8 mm with the slow relay, P serves a larger share of legitimate requests than F and uses fewer than
  0.5 challenges per command.
- H6: the searched adversary finds no unsafe run against P at 8 mm in 300 runs.

## Changes made before freezing, after pilot runs
The predictions H1 to H6 are word for word as drafted. They were written before any run, but pilot results had
been seen by the time this file was frozen.

1. **Refill corrected** (was 3.0 L/min, on below 2100). The normal 8 mm drain alone passes about 3.2 L/min at
   2100 counts, so that refill could not recover the tank. A stronger refill switching on at 2100 would keep the
   level above the safe limit without any guard. Now 12 L/min, on below 900.
2. **Second outcome added:** runs with a dose started more than 21 counts (the sensor error) below 2000.
   Counters only has no noise margin, and in the pilot it crossed 2000 by small amounts even with an honest relay.
   H2 is still judged on the original outcome; both are reported.
3. **Details fixed:** start level uniform 2200 to 3900; reading error uniform +-20 (guard told 21); a request
   accepted during a dose restarts the 5 s timer; delay-all holds every message, anchors included, for one time per
   run drawn from 3 to 15 s, and does not attack.
4. **Search budget:** scale 10 of the existing search, 8 runs per strategy.
5. **Seeds:** pilot 1000, 2000, 3000, 4000. Confirmatory 500000 (main) and 900000 (search), not used before.

Confirmatory commands:

    python3 -B tank_study.py main   --seed-base 500000 --runs 100 --out results/main
    python3 -B tank_study.py search --seed-base 900000 --scale 10 --confirm 300 --out results/search

The emulated-board cross-check script is not written yet. It is secondary, has no prediction, and will be hashed
separately before it is run.

Failed predictions are reported as failures. No change to model, settings or predictions after the first
confirmatory run.

## Where it runs
1. Main runs: the compiled guard logic on the existing virtual-clock simulator (fast and repeatable).
2. Cross-check: a few runs on the two emulated ESP32 boards, P and C only. First measure the clock drift
   between the two emulators; if it exceeds 100 ppm, report it and do not treat guard results there as valid.

## Before the first confirmatory run
- Pilot runs with separate seeds, only to find coding errors; labelled exploratory.
- Record hashes of this file and the code, and put a dated copy somewhere external (for example a pushed
  public commit or an OSF registration), so the timing does not rest on our own hashes.

## Limits
The physics is idealised (no waves, leaks other than the drain, sensor lag or bias). One tank size.
Sensor node, keys and time stamps are trusted.
