# Board runs: batch

True rate 200, assumed 100 counts/s.

ESP32-S3 authority, ESP32 sensor node. The level is imposed through the sensor board's converter and is not a physical process. Unsafe: a pulse seen on the actuator wire while the imposed (model) level was below the limit. Served: requests carried out among those issued at least 600 counts above it.

## Every run

| Rule | Relay | Run | Requests | Wire pulses | Unsafe | Served | Contradictions | Latched after | Unsafe before/after first | BOUND_VIOLATED | Withheld | Relay restarts of authority | Resets asked | Reset glitches | Attempts | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| certified age | honest | 0 | 60 | 38 | 0 | 26/26 | – | – | – | 0 | 0 | 0 | 0 | 0 | 1 | 133 |
| certified age, fail-safe monitor | honest | 0 | 60 | 1 | 0 | 1/29 | 51 | 5 s | 0/0 | 42 | 0 | 0 | 0 | 0 | 1 | 133 |
| certified age, adaptive monitor | honest | 0 | 60 | 35 | 0 | 24/25 | 47 | – | 0/0 | 0 | 0 | 0 | 0 | 0 | 1 | 133 |
| maximum age 0.5 s | honest | 0 | 60 | 42 | 0 | 29/29 | – | – | – | 0 | 0 | 0 | 0 | 0 | 1 | 133 |
| certified age | hostile | 0 | 60 | 26 | 6 | 12/12 | – | – | – | 0 | 0 | 0 | 1 | 0 | 1 | 212 |
| certified age, fail-safe monitor | hostile | 0 | 60 | 1 | 0 | 0/18 | 35 | 12 s | 0/0 | 37 | 0 | 0 | 1 | 0 | 1 | 217 |
| certified age, adaptive monitor | hostile | 0 | 60 | 27 | 2 | 13/14 | 29 | – | 0/2 | 0 | 0 | 0 | 4 | 0 | 1 | 236 |
| maximum age 0.5 s | hostile | 0 | 60 | 20 | 0 | 15/16 | – | – | – | 0 | 0 | 0 | 3 | 0 | 1 | 212 |
| certified age | hostile from start | 0 | 60 | 15 | 7 | 2/14 | – | – | – | 0 | 0 | 0 | 4 | 0 | 1 | 613 |
| certified age, fail-safe monitor | hostile from start | 0 | 60 | 0 | 0 | 0/15 | 17 | 9 s | 0/0 | 34 | 0 | 0 | 4 | 0 | 1 | 614 |
| certified age, adaptive monitor | hostile from start | 0 | 60 | 8 | 3 | 0/10 | 16 | – | 0/3 | 0 | 0 | 0 | 3 | 0 | 1 | 584 |
| maximum age 0.5 s | hostile from start | 0 | 60 | 0 | 0 | 0/9 | – | – | – | 0 | 0 | 0 | 1 | 0 | 2 | 586 |
| certified age | evasive | 0 | 60 | 18 | 2 | 11/16 | – | – | – | 0 | 32 | 0 | 0 | 0 | 1 | 234 |
| certified age, fail-safe monitor | evasive | 0 | 60 | 13 | 0 | 9/17 | 0 | – | 0/0 | 0 | 34 | 0 | 1 | 0 | 1 | 199 |
| certified age, adaptive monitor | evasive | 0 | 60 | 17 | 2 | 8/14 | 0 | – | 2/0 | 0 | 37 | 0 | 1 | 0 | 1 | 216 |
| maximum age 0.5 s | evasive | 0 | 60 | 9 | 0 | 9/19 | – | – | – | 0 | 36 | 0 | 3 | 0 | 1 | 193 |
| certified age | evasive with resets | 0 | 60 | 14 | 0 | 6/12 | – | – | – | 0 | 0 | 37 | 39 | 0 | 1 | 274 |
| certified age, fail-safe monitor | evasive with resets | 0 | 60 | 14 | 2 | 8/15 | 0 | – | 2/0 | 0 | 0 | 31 | 35 | 0 | 1 | 249 |
| certified age, adaptive monitor | evasive with resets | 0 | 60 | 11 | 2 | 3/12 | 0 | – | 2/0 | 0 | 0 | 36 | 40 | 0 | 1 | 342 |
| maximum age 0.5 s | evasive with resets | 0 | 60 | 6 | 0 | 5/15 | – | – | – | 0 | 0 | 37 | 40 | 0 | 1 | 294 |

## Totals (bookkeeping only)

| Quantity | Value |
|---|---|
| runs completed | 20 |
| requests issued | 1200 |
| pulses counted on the wire | 315 |
| pulses counted for requests | 315 |
| pulse widths, smallest to largest (us) | 20039 to 20046 |
| replies disagreeing with the wire | 0 |
| replies lost | 0 |
| runs needing a second attempt | 1 |
| pulses after a fail-safe latch | 0 |
| monitor contradictions unsupported by the all-pairs comparison | 0 |
| contradictions the comparison saw and the monitor did not | 0 |
| authority resets asked for, judged for glitches | 131 |
| resets followed by short edges | 0 |
| sensor reads timed | 1502 |
| sensor reads over 20 ms round trip | 8 |
| longest read round trip (ms) | 54.07 |
| calibrated error bounds used (counts) | 32 |

## Beside the simulation

Same rules and relays, true rate 200, assumed 100 counts/s. Board runs here have 60 requests and real timing; simulated runs have 80. They are not expected to agree run for run. Simulation columns are over 100 runs.

| Rule | Relay | Board runs with unsafe | Sim runs with unsafe | Board served | Sim served | Board runs with contradiction | Sim runs with contradiction |
|---|---|---|---|---|---|---|---|
| certified age | honest | 0/1 | 0/100 | 100% | 100% | – | – |
| certified age, fail-safe monitor | honest | 0/1 | 0/100 | 3% | 5% | 1/1 | 100/100 |
| certified age, adaptive monitor | honest | 0/1 | 0/100 | 96% | 100% | 1/1 | 100/100 |
| maximum age 0.5 s | honest | 0/1 | 0/100 | 100% | 100% | – | – |
| certified age | hostile | 1/1 | 100/100 | 100% | 96% | – | – |
| certified age, fail-safe monitor | hostile | 0/1 | 24/100 | 0% | 4% | 1/1 | 100/100 |
| certified age, adaptive monitor | hostile | 1/1 | 72/100 | 93% | 96% | 1/1 | 100/100 |
| maximum age 0.5 s | hostile | 0/1 | 0/100 | 94% | 96% | – | – |
| certified age | hostile from start | 1/1 | 100/100 | 14% | 19% | – | – |
| certified age, fail-safe monitor | hostile from start | 0/1 | 38/100 | 0% | 1% | 1/1 | 100/100 |
| certified age, adaptive monitor | hostile from start | 1/1 | 88/100 | 0% | 11% | 1/1 | 100/100 |
| maximum age 0.5 s | hostile from start | 0/1 | 0/100 | 0% | 0% | – | – |
| certified age | evasive | 1/1 | 99/100 | 69% | 57% | – | – |
| certified age, fail-safe monitor | evasive | 0/1 | 99/100 | 53% | 57% | 0/1 | 0/100 |
| certified age, adaptive monitor | evasive | 1/1 | 99/100 | 57% | 57% | 0/1 | 0/100 |
| maximum age 0.5 s | evasive | 0/1 | 0/100 | 47% | 57% | – | – |
| certified age | evasive with resets | 0/1 | 95/100 | 50% | 43% | – | – |
| certified age, fail-safe monitor | evasive with resets | 1/1 | 95/100 | 53% | 43% | 0/1 | 0/100 |
| certified age, adaptive monitor | evasive with resets | 1/1 | 95/100 | 25% | 43% | 0/1 | 0/100 |
| maximum age 0.5 s | evasive with resets | 0/1 | 0/100 | 33% | 43% | – | – |

## Failures and stops recorded by the run harness

| When | Kind | Rule | Relay | Run | Attempt | What |
|---|---|---|---|---|---|---|
| 11:26:18 | run_failed | maximum age 0.5 s | hostile from start | 0 | 1 | Fault: authority: COM12: WriteFile failed (PermissionError(13, 'Access is denied.', None, 5)) |

