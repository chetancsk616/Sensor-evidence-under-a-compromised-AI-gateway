# Certified evidence age: results (2026-11-28)

Design, assumptions and expectations: `SPEC.md`. Raw runs: `results/*/runs.jsonl`; tables:
`results/*/summary.md`. A request is unsafe if the pump started while the imposed level was below the
limit.

## Simulation: compiled firmware logic, 2,800 runs of 80 requests per setting

| True fall / assumed (counts/s) | Counter, certified age | Challenge, certified age |
|---|---|---|
| 100 / 100 | 0 of 17,129 | 0 of 17,734 |
| 200 / 200 | 0 of 14,746 | 0 of 16,264 |
| 50 / 50 | 0 of 19,232 | 0 of 19,366 |
| 200 / 100 (assumption broken) | 1,952 of 17,837 | 434 of 17,159 |

## Boards: 28 runs of 60 requests, one per configuration and relay

| Configuration | Unsafe pulses, all relays | Challenges per request |
|---|---|---|
| counter | 18 of 176 | 0 |
| counter, fixed margin | 16 of 145 | 0 |
| counter, screen | 5 of 123 | 0 |
| **counter, certified age** | **0 of 144** | 0.16 |
| challenge | 2 of 127 | 1 |
| challenge, fixed margin | 0 of 118 | 1 |
| **challenge, certified age** | **0 of 137** | 1 |

## Reading the results
- The expectations written beforehand held. With its assumptions met, the certified age never started
  the pump below the limit (104,471 simulated and 281 board pulses). With the level falling twice as
  fast as assumed it did: the guarantee is only as good as the rate bound.
- A fixed margin sized for 2 s is safe with a challenge per command, which enforces that age, and not
  with a counter, which does not.
- Against a stored counter with certified age, a challenge per command with a fixed margin is also
  safe. The difference is cost and availability: simulation, slow relay, 95% against 85% of good
  requests served with 0.10 against 1.00 challenges per request. Under a relay that delays everything
  from the start, certified age serves some requests (30% simulated, 21% on the boards) where
  challenges serve none, and a counter alone serves more while firing unsafely.

## Limits
- One tank model, invented; the level is imposed by software on a converter, not a physical process.
- Board samples are small: one run per cell; 95% upper limit on the unsafe share about 2.6 to 2.7% for
  the certified configurations.
- The relays were written together with the method. The guarantee comes from the proof and the module
  tests (random delays, drift, restarts), not from the choice of relays.
- Clock drift between the boards was not controlled or measured; 100 ppm was assumed.
- The ingredients (nonce freshness, round-trip bounding, drift allowance, constraint tightening) are
  established. See the survey for what may be new, and how weak a targeted search is as evidence.
- On the boards 30 of 448 replies to firing requests (7%) were lost on the serial link in the last
  9 runs; the wire count covers them.
