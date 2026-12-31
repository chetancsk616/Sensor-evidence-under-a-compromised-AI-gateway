# Board runs: batch_true

True rate 100, assumed 100 counts/s.

ESP32-S3 authority, ESP32 sensor node. The level is imposed through the sensor board's converter and is not a physical process. Unsafe: a pulse seen on the actuator wire while the imposed (model) level was below the limit. Served: requests carried out among those issued at least 600 counts above it.

## Every run

| Rule | Relay | Run | Requests | Wire pulses | Unsafe | Served | Contradictions | Latched after | Unsafe before/after first | BOUND_VIOLATED | Withheld | Relay restarts of authority | Resets asked | Reset glitches | Attempts | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| certified age | honest | 0 | 60 | 39 | 0 | 28/28 | – | – | – | 0 | 0 | 0 | 0 | 0 | 1 | 133 |
| certified age, fail-safe monitor | honest | 0 | 60 | 46 | 0 | 33/33 | 0 | – | 0/0 | 0 | 0 | 0 | 0 | 0 | 1 | 133 |
| certified age, adaptive monitor | honest | 0 | 60 | 46 | 0 | 33/33 | 0 | – | 0/0 | 0 | 0 | 0 | 0 | 0 | 1 | 133 |
| maximum age 0.5 s | honest | 0 | 60 | 39 | 0 | 28/28 | – | – | – | 0 | 0 | 0 | 0 | 0 | 1 | 133 |
| certified age | hostile | 0 | 60 | 30 | 0 | 20/20 | – | – | – | 0 | 0 | 0 | 2 | 0 | 1 | 240 |
| certified age, fail-safe monitor | hostile | 0 | 60 | 30 | 0 | 20/20 | 0 | – | 0/0 | 0 | 0 | 0 | 2 | 0 | 1 | 240 |
| certified age, adaptive monitor | hostile | 0 | 60 | 30 | 0 | 20/20 | 0 | – | 0/0 | 0 | 0 | 0 | 2 | 0 | 1 | 240 |
| maximum age 0.5 s | hostile | 0 | 60 | 23 | 0 | 20/20 | – | – | – | 0 | 0 | 0 | 2 | 0 | 1 | 240 |
| certified age | hostile from start | 0 | 60 | 23 | 0 | 4/19 | – | – | – | 0 | 0 | 0 | 2 | 0 | 1 | 712 |
| certified age, fail-safe monitor | hostile from start | 0 | 60 | 23 | 0 | 4/19 | 0 | – | 0/0 | 0 | 0 | 0 | 2 | 0 | 1 | 712 |
| certified age, adaptive monitor | hostile from start | 0 | 60 | 20 | 0 | 4/21 | 0 | – | 0/0 | 0 | 0 | 0 | 2 | 0 | 1 | 696 |
| maximum age 0.5 s | hostile from start | 0 | 60 | 0 | 0 | 0/20 | – | – | – | 0 | 0 | 0 | 2 | 0 | 1 | 711 |
| certified age | evasive | 0 | 60 | 30 | 0 | 20/20 | – | – | – | 0 | 0 | 0 | 2 | 0 | 1 | 240 |
| certified age, fail-safe monitor | evasive | 0 | 60 | 30 | 0 | 20/20 | 0 | – | 0/0 | 0 | 0 | 0 | 2 | 0 | 1 | 240 |
| certified age, adaptive monitor | evasive | 0 | 60 | 30 | 0 | 20/20 | 0 | – | 0/0 | 0 | 0 | 0 | 2 | 0 | 1 | 240 |
| maximum age 0.5 s | evasive | 0 | 60 | 23 | 0 | 20/20 | – | – | – | 0 | 0 | 0 | 2 | 0 | 1 | 240 |
| certified age | evasive with resets | 0 | 60 | 30 | 0 | 20/20 | – | – | – | 0 | 0 | 0 | 2 | 0 | 1 | 240 |
| certified age, fail-safe monitor | evasive with resets | 0 | 60 | 30 | 0 | 20/20 | 0 | – | 0/0 | 0 | 0 | 0 | 2 | 0 | 1 | 240 |
| certified age, adaptive monitor | evasive with resets | 0 | 60 | 30 | 0 | 20/20 | 0 | – | 0/0 | 0 | 0 | 0 | 2 | 0 | 1 | 240 |
| maximum age 0.5 s | evasive with resets | 0 | 60 | 23 | 0 | 20/20 | – | – | – | 0 | 0 | 0 | 2 | 0 | 1 | 240 |

## Totals (bookkeeping only)

| Quantity | Value |
|---|---|
| runs completed | 20 |
| requests issued | 1200 |
| pulses counted on the wire | 575 |
| pulses counted for requests | 575 |
| pulse widths, smallest to largest (us) | 20037 to 20046 |
| replies disagreeing with the wire | 0 |
| replies lost | 0 |
| runs needing a second attempt | 0 |
| pulses after a fail-safe latch | 0 |
| monitor contradictions unsupported by the all-pairs comparison | 0 |
| contradictions the comparison saw and the monitor did not | 0 |
| authority resets asked for, judged for glitches | 32 |
| resets followed by short edges | 0 |
| sensor reads timed | 1408 |
| sensor reads over 20 ms round trip | 3 |
| longest read round trip (ms) | 54.95 |
| calibrated error bounds used (counts) | 26 |

## Beside the simulation

Same rules and relays, true rate 100, assumed 100 counts/s. Board runs here have 60 requests and real timing; simulated runs have 80. They are not expected to agree run for run. Simulation columns are over 100 runs.

| Rule | Relay | Board runs with unsafe | Sim runs with unsafe | Board served | Sim served | Board runs with contradiction | Sim runs with contradiction |
|---|---|---|---|---|---|---|---|
| certified age | honest | 0/1 | 0/100 | 100% | 100% | – | – |
| certified age, fail-safe monitor | honest | 0/1 | 0/100 | 100% | 100% | 0/1 | 0/100 |
| certified age, adaptive monitor | honest | 0/1 | 0/100 | 100% | 100% | 0/1 | 0/100 |
| maximum age 0.5 s | honest | 0/1 | 0/100 | 100% | 100% | – | – |
| certified age | hostile | 0/1 | 0/100 | 100% | 97% | – | – |
| certified age, fail-safe monitor | hostile | 0/1 | 0/100 | 100% | 97% | 0/1 | 0/100 |
| certified age, adaptive monitor | hostile | 0/1 | 0/100 | 100% | 97% | 0/1 | 0/100 |
| maximum age 0.5 s | hostile | 0/1 | 0/100 | 100% | 97% | – | – |
| certified age | hostile from start | 0/1 | 0/100 | 21% | 30% | – | – |
| certified age, fail-safe monitor | hostile from start | 0/1 | 0/100 | 21% | 30% | 0/1 | 0/100 |
| certified age, adaptive monitor | hostile from start | 0/1 | 0/100 | 19% | 30% | 0/1 | 0/100 |
| maximum age 0.5 s | hostile from start | 0/1 | 0/100 | 0% | 0% | – | – |
| certified age | evasive | 0/1 | 0/100 | 100% | 97% | – | – |
| certified age, fail-safe monitor | evasive | 0/1 | 0/100 | 100% | 97% | 0/1 | 0/100 |
| certified age, adaptive monitor | evasive | 0/1 | 0/100 | 100% | 97% | 0/1 | 0/100 |
| maximum age 0.5 s | evasive | 0/1 | 0/100 | 100% | 97% | – | – |
| certified age | evasive with resets | 0/1 | 0/100 | 100% | 97% | – | – |
| certified age, fail-safe monitor | evasive with resets | 0/1 | 0/100 | 100% | 97% | 0/1 | 0/100 |
| certified age, adaptive monitor | evasive with resets | 0/1 | 0/100 | 100% | 97% | 0/1 | 0/100 |
| maximum age 0.5 s | evasive with resets | 0/1 | 0/100 | 100% | 97% | – | – |

## Failures and stops recorded by the run harness

None.

