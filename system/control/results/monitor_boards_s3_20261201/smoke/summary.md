# Board runs: smoke

ESP32-S3 authority, ESP32 sensor node. The level is imposed through the sensor board's converter and is not a physical process. Unsafe: a pulse seen on the actuator wire while the imposed (model) level was below the limit. Served: requests carried out among those issued at least 600 counts above it.

## Every run

| Rule | Relay | Run | Requests | Wire pulses | Unsafe | Served | Contradictions | Latched after | Unsafe before/after first | BOUND_VIOLATED | Withheld | Relay restarts of authority | Resets asked | Reset glitches | Attempts | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| certified age | honest | 0 | 15 | 10 | 0 | 8/8 | – | – | – | 0 | 0 | 0 | 0 | 0 | 1 | 42 |
| certified age, fail-safe monitor | honest | 0 | 15 | 1 | 0 | 1/8 | 12 | 5 s | 0/0 | 10 | 0 | 0 | 0 | 0 | 1 | 42 |
| certified age, adaptive monitor | honest | 0 | 15 | 10 | 0 | 8/8 | 12 | – | 0/0 | 0 | 0 | 0 | 0 | 0 | 1 | 42 |
| maximum age 0.5 s | honest | 0 | 15 | 10 | 0 | 8/8 | – | – | – | 0 | 0 | 0 | 0 | 0 | 1 | 42 |
| certified age | hostile | 0 | 15 | 8 | 2 | 4/4 | – | – | – | 0 | 0 | 0 | 0 | 0 | 1 | 51 |
| certified age, fail-safe monitor | hostile | 0 | 15 | 1 | 0 | 0/4 | 10 | 12 s | 0/0 | 7 | 0 | 0 | 0 | 0 | 1 | 51 |
| certified age, adaptive monitor | hostile | 0 | 15 | 6 | 0 | 4/4 | 10 | – | 0/0 | 0 | 0 | 0 | 0 | 0 | 1 | 51 |
| maximum age 0.5 s | hostile | 0 | 15 | 4 | 0 | 4/4 | – | – | – | 0 | 0 | 0 | 0 | 0 | 1 | 51 |
| certified age | evasive with resets | 0 | 15 | 4 | 0 | 2/5 | – | – | – | 0 | 0 | 7 | 8 | 0 | 1 | 70 |
| certified age, fail-safe monitor | evasive with resets | 0 | 15 | 4 | 0 | 2/5 | 0 | – | 0/0 | 0 | 0 | 7 | 8 | 0 | 1 | 70 |
| certified age, adaptive monitor | evasive with resets | 0 | 15 | 4 | 0 | 2/5 | 0 | – | 0/0 | 0 | 0 | 7 | 8 | 0 | 1 | 70 |
| maximum age 0.5 s | evasive with resets | 0 | 15 | 3 | 0 | 1/4 | – | – | – | 0 | 0 | 9 | 9 | 0 | 1 | 66 |

## Totals (bookkeeping only)

| Quantity | Value |
|---|---|
| runs completed | 12 |
| requests issued | 180 |
| pulses counted on the wire | 65 |
| pulses counted for requests | 65 |
| pulse widths, smallest to largest (us) | 20039 to 20047 |
| replies disagreeing with the wire | 0 |
| replies lost | 0 |
| runs needing a second attempt | 0 |
| pulses after a fail-safe latch | 0 |
| monitor contradictions unsupported by the all-pairs comparison | 0 |
| contradictions the comparison saw and the monitor did not | 0 |
| authority resets asked for, judged for glitches | 28 |
| resets followed by short edges | 0 |
| sensor reads timed | 225 |
| sensor reads over 20 ms round trip | 1 |
| longest read round trip (ms) | 53.83 |
| calibrated error bounds used (counts) | 32 |

## Beside the simulation

Same rules and relays, true rate 200, assumed 100 counts/s. Board runs have 60 requests and real timing; simulated runs have 80. They are not expected to agree run for run. Simulation columns are over 100 runs.

| Rule | Relay | Board runs with unsafe | Sim runs with unsafe | Board served | Sim served | Board runs with contradiction | Sim runs with contradiction |
|---|---|---|---|---|---|---|---|
| certified age | honest | 0/1 | 0/100 | 100% | 100% | – | – |
| certified age, fail-safe monitor | honest | 0/1 | 0/100 | 12% | 5% | 1/1 | 100/100 |
| certified age, adaptive monitor | honest | 0/1 | 0/100 | 100% | 100% | 1/1 | 100/100 |
| maximum age 0.5 s | honest | 0/1 | 0/100 | 100% | 100% | – | – |
| certified age | hostile | 1/1 | 100/100 | 100% | 96% | – | – |
| certified age, fail-safe monitor | hostile | 0/1 | 24/100 | 0% | 4% | 1/1 | 100/100 |
| certified age, adaptive monitor | hostile | 0/1 | 72/100 | 100% | 96% | 1/1 | 100/100 |
| maximum age 0.5 s | hostile | 0/1 | 0/100 | 100% | 96% | – | – |
| certified age | evasive with resets | 0/1 | 95/100 | 40% | 43% | – | – |
| certified age, fail-safe monitor | evasive with resets | 0/1 | 95/100 | 40% | 43% | 0/1 | 0/100 |
| certified age, adaptive monitor | evasive with resets | 0/1 | 95/100 | 40% | 43% | 0/1 | 0/100 |
| maximum age 0.5 s | evasive with resets | 0/1 | 0/100 | 25% | 43% | – | – |

## Failures and stops recorded by the run harness

None.

