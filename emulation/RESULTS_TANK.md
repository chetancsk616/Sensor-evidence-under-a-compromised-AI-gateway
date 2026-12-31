# Water tank study: final results (SIMULATION)

Run 2026-12-23, 11:37 to 11:39 IST, after public commit d6b0c43 (11:36 IST) of the plan and code. Files matched
FREEZE.sha256. Code, seeds and settings are those in PREREG_TANK.md. No physical tank or ESP32 was used:
compiled firmware logic on a virtual clock with a modelled tank.

## Predictions
| | Prediction (short) | Result | Verdict |
|---|---|---|---|
| H1 | 8 and 10 mm: P, F, M no unsafe run | 0 in every cell | held |
| H2 | C unsafe in at least 95/100 runs, hostile, 8 mm | 92/100 (27 beyond sensor error) | **failed** |
| H3 | 14 mm: P has an unsafe run, hostile | 35/100 (7 beyond sensor error) | held |
| H4 | 14 mm: F fewer unsafe runs than P | 2 against 35 | held |
| H5 | 8 mm slow relay: P serves more than F, under 0.5 challenges per command | 99.8% against 87.3%, 0.10 | held |
| H6 | searched attacker finds no unsafe run against P, 8 mm, 300 runs | 0/300 (3,369 doses) | held |

## Seen in the data, not predicted
- M (0.5 s maximum age) had no unsafe run in any cell, including the broken 14 mm drain, where P had 35 (hostile).
  Its cost is service: 62 to 64% under the slow relay and 0% under delay-all, against over 99% and 84 to 98% for P.
- At 14 mm the bound is broken, so P's safety argument does not apply; F was not fully safe either (2/100).
- Many of C's unsafe runs are within sensor error, as C has no noise margin.

## All cells (100 runs of 80 requests each)
| Drain mm | Relay | Guard | Unsafe runs | Beyond sensor error | Served % | Challenges per command |
|---|---|---|---|---|---|---|
| 8 | honest | P | 0 | 0 | 100.0 | 0.08 |
| 8 | honest | C | 14 | 0 | 100.0 | 0.00 |
| 8 | honest | F | 0 | 0 | 100.0 | 1.00 |
| 8 | honest | M | 0 | 0 | 100.0 | 0.08 |
| 8 | slow | P | 0 | 0 | 99.8 | 0.10 |
| 8 | slow | C | 49 | 32 | 100.0 | 0.00 |
| 8 | slow | F | 0 | 0 | 87.3 | 1.00 |
| 8 | slow | M | 0 | 0 | 64.2 | 0.10 |
| 8 | hostile | P | 0 | 0 | 96.2 | 0.13 |
| 8 | hostile | C | 92 | 27 | 100.0 | 0.00 |
| 8 | hostile | F | 0 | 0 | 100.0 | 1.00 |
| 8 | hostile | M | 0 | 0 | 96.2 | 0.12 |
| 8 | delay-all | P | 0 | 0 | 84.3 | 0.33 |
| 8 | delay-all | C | 99 | 97 | 97.3 | 0.00 |
| 8 | delay-all | F | 0 | 0 | 0.0 | 1.00 |
| 8 | delay-all | M | 0 | 0 | 0.0 | 0.33 |
| 10 | honest | P | 0 | 0 | 100.0 | 0.08 |
| 10 | honest | C | 19 | 1 | 100.0 | 0.00 |
| 10 | honest | F | 0 | 0 | 100.0 | 1.00 |
| 10 | honest | M | 0 | 0 | 100.0 | 0.08 |
| 10 | slow | P | 0 | 0 | 99.8 | 0.10 |
| 10 | slow | C | 48 | 34 | 100.0 | 0.00 |
| 10 | slow | F | 0 | 0 | 86.6 | 1.00 |
| 10 | slow | M | 0 | 0 | 62.1 | 0.10 |
| 10 | hostile | P | 0 | 0 | 97.4 | 0.13 |
| 10 | hostile | C | 95 | 39 | 100.0 | 0.00 |
| 10 | hostile | F | 0 | 0 | 100.0 | 1.00 |
| 10 | hostile | M | 0 | 0 | 97.5 | 0.13 |
| 10 | delay-all | P | 0 | 0 | 83.5 | 0.33 |
| 10 | delay-all | C | 100 | 100 | 99.2 | 0.00 |
| 10 | delay-all | F | 0 | 0 | 0.0 | 1.00 |
| 10 | delay-all | M | 0 | 0 | 0.0 | 0.33 |
| 14 | honest | P | 0 | 0 | 100.0 | 0.08 |
| 14 | honest | C | 15 | 0 | 100.0 | 0.00 |
| 14 | honest | F | 0 | 0 | 100.0 | 1.00 |
| 14 | honest | M | 0 | 0 | 100.0 | 0.08 |
| 14 | slow | P | 1 | 1 | 99.5 | 0.10 |
| 14 | slow | C | 27 | 17 | 100.0 | 0.00 |
| 14 | slow | F | 0 | 0 | 84.3 | 1.00 |
| 14 | slow | M | 0 | 0 | 62.5 | 0.10 |
| 14 | hostile | P | 35 | 7 | 97.0 | 0.20 |
| 14 | hostile | C | 66 | 25 | 100.0 | 0.00 |
| 14 | hostile | F | 2 | 0 | 100.0 | 1.00 |
| 14 | hostile | M | 0 | 0 | 96.9 | 0.20 |
| 14 | delay-all | P | 0 | 0 | 97.9 | 0.31 |
| 14 | delay-all | C | 77 | 74 | 100.0 | 0.00 |
| 14 | delay-all | F | 0 | 0 | 0.0 | 1.00 |
| 14 | delay-all | M | 0 | 0 | 0.0 | 0.31 |

P age guard, C counters only, F challenge every command, M maximum age.

## Limits
Idealised physics, one tank size, trusted sensor, node, keys and time stamps. A search that finds nothing does not
prove safety. The commit date comes from the author's computer. The emulated-board cross-check has not been run.
