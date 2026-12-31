# Certified evidence age: results (2026-11-28; rate monitor added 2026-11-30)

The rate-monitor results are in the last two sections: simulation (2026-11-30), then boards (2026-12-01).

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

## Rate monitor (2026-11-30): simulation only

Design and policies: `SPEC.md`, "Rate monitor". Expectations: amendment 4, written before these runs.
Reproduce with `bash run_monitor.sh` (WSL, after `tests/host/run.sh`). Raw runs:
`results/monitor_*/runs.jsonl`; all tables and paired run-by-run differences:
`results/monitor_summary.md`. 19,200 runs of 80 requests: four rate settings, six relays, eight
configurations, 100 runs per cell. The level is imposed by software on the compiled authority and
sensor code on a virtual clock. **No board was used and there is no tank.**

### Rate assumption broken (true 200, assumed 100 counts/s)

Relays honest, slow, hostile and hostile from start together (the relays of the earlier tables):

| Stored counter with | Unsafe starts | Good requests served | Runs latched |
|---|---|---|---|
| certified age | 1,952 of 17,837 | 81.3% | - |
| certified age, adaptive monitor (empirical) | 379 of 15,350 | 79.9% | none |
| certified age, fail-safe monitor | 68 of 586 | 3.4% | 400 of 400 |
| maximum age 0.5 s | 0 of 11,201 | 68.7% | - |
| maximum age 0.5 s, fail-safe monitor | 0 of 371 | 2.9% | 400 of 400 |
| maximum age 2 s | 84 of 12,447 | 75.1% | - |
| maximum age 5 s | 229 of 11,850 | 78.9% | - |
| maximum age 10 s | 543 of 8,252 | 54.5% | - |

Relays that know the bound, evasive and evasive with resets together:

| Stored counter with | Unsafe starts | Good requests served | Runs with a contradiction |
|---|---|---|---|
| certified age, with no monitor, fail-safe or adaptive (identical) | 675 of 3,822 | 50.3% | 0 of 200 |
| maximum age 0.5 s, with or without fail-safe monitor | 0 of 2,090 | 50.3% | 0 of 200 |
| maximum age 2 s / 5 s / 10 s | 12 of 2,500 / 27 of 2,779 / 284 of 2,621 | 50.3 / 50.3 / 43.2% | - |

Time from the first plant segment faster than assumed to the first contradiction (seconds; median,
90th percentile, largest): honest 5.3, 13.2, 32.1; slow 5.6, 14.0, 33.1; hostile 10.3, 28.1, 69.2;
hostile from start 21.1, 43.3, 79.7. Evasive relays: never.

### Rate assumption holds (100/100, 200/200, 50/50)

No contradiction in any run, no unsafe start in any configuration, and every monitored configuration
made the same decisions as its unmonitored one. The certified-age and fixed-age runs on the four earlier
relays are identical to those of amendment 3 (2,000 runs compared per setting).

### What this shows
- The expectations of amendment 4 held (the checks are listed at the end of the summary).
- The fail-safe monitor **did not make the actions it allowed safer**. Its smaller count of unsafe
  starts comes from stopping: the share of unsafe starts among the pulses it let through was 11.6%,
  against 10.9% without it. Under the hostile relays 24 and 38 of 100 runs had an unsafe start before the
  first contradiction. No start followed a latch.
- Its cost is availability, also where nothing unsafe would have happened: with the honest relay and the
  broken assumption, certified age alone started the pump 5,633 times with none unsafe, and the latch cut
  good requests served from 99.7% to 4.9%. The latch was never reset within a run, so this share depends
  on the run length.
- A relay that knows the bound and withholds, or restarts the authority before delivering, was never
  detected, while unsafe starts under certified age occurred in 99 and 95 of 100 runs. Against such a
  relay the monitor gives nothing.
- The adaptive policy removed much of the exposure in these runs at little cost, but unsafe starts
  remained (379, of which 311 after it had already seen a contradiction) and it
  did nothing against the evasive relays. It carries no guarantee.
- **The zero for the 0.5 s maximum age is not a safety result.** Its margin is 81 counts (error 21 plus
  100 counts/s for 0.6 s). At 200 counts/s the level and the error together can differ from the reading by
  141 counts, so the rule permits a start up to 60 counts below the limit. None occurred in this plant
  with these relays. A fixed age is safe only if its margin is computed with a valid rate bound.
- The monitor reported every contradiction that a comparison of all delivered pairs found (55,384
  deliveries in monitored configurations) and none that it did not. This is a property of these request
  rates: in a random test with irregular histories, 3,000 of them faster than the bounds, keeping
  everything found a contradiction in 2,536 and the 16-reading history in 2,519.

### Cost
320 bytes of state on the PC build; 105 to 128 ns per reading with a full history (five runs, laptop
i7-13650HX, gcc -O2, WSL). One storage write when the latch is set. **Per-reading cost not measured on the ESP32.** The
firmware was flashed later to an ESP32-S3 authority (2026-12-01); see the boards section below.

## Boards: rate monitor with an ESP32-S3 authority (2026-12-01 and 02)

A focused check of the embedded implementation. The level is imposed by software through the sensor
board's converter: **this is not a tank or any physical process.** One run per cell. No novelty claim
rests on it. This section replaces the statement above that the monitor firmware had not been flashed.

### Setup
| | Authority | Sensor node |
|---|---|---|
| Chip | ESP32-S3 rev 0.2, 8 MB flash, `b4:3a:45:3f:b5:3c` | ESP32-D0WD-V3 rev 3.1, `8c:94:df:93:d2:24` |
| Port | COM12 (UART bridge, CH343) | COM6 (CP210x) |
| Pins | actuator output GPIO5, converter input GPIO4 | level output GPIO25, pulse observer GPIO26 |
| Firmware SHA-256 (start) | `d6824d26b5a293fc` | `eac6eee354abf171` |

Wires: GND to GND, sensor GPIO25 to S3 GPIO4, S3 GPIO5 to sensor GPIO26. The operator confirmed that
nothing else, no pump, valve or process, was attached. ESP-IDF 5.3.1, uncommitted working tree on commit
`69880d1`. No eFuse was touched.

**The authority is not the chip of the earlier board runs** (an original ESP32). That board could not be
used: see Failures. Changes for the S3: pin numbers behind chip checks in the authority and self-test
programs, `sdkconfig.s3.defaults`, `build_s3.ps1`. Monitor and decision code are unchanged.

### Commands (from `system/`)
    .\build.ps1 -App selftest -Port COM6          then  python host\selftest.py --port COM6  --out <file>
    .\build_s3.ps1 -App selftest -Port COM12      then  python host\selftest.py --port COM12 --out <file>
    .\build.ps1 -App sensor -Port COM6            then  .\build_s3.ps1 -App authority -Port COM12
    cd control      (R = results\monitor_boards_s3_20261201;  P = --auth COM12 --sensor COM6)
    python hw_check.py P --out R\checks
    python hw_reset_pulses.py P --out R\reset_pulses
    python hw_timing.py P --out R\timing
    python hw_timing.py P --out R\timing_drift2 --reads 0 --minutes 20
    python hw_tank.py P --out R\smoke --runs 1 --requests 15 --true-fall 200 --told-fall 100
        --configs "<the 4 rules below>" --relays "honest;hostile;evasive with resets"
    python hw_tank.py P --out R\batch --runs 1 --requests 60 --true-fall 200 --told-fall 100
        --configs "<the 4 rules below>" --relays "honest;hostile;hostile from start;evasive;evasive with resets"
    python analyze_hw_monitor.py R\batch results\monitor_sim_fast_unknown
    python hw_tank.py P --out R\batch_true ... --true-fall 100 --told-fall 100      (as R\batch otherwise)
    python analyze_hw_monitor.py R\batch_true results\monitor_sim
    .\run_reset_test.ps1 -Out R\reset_before -Stim 200        (also -Stim 0 -Blocks 2; R\reset_after)

`hw_tank.py` runs `tank.py` unchanged and adds checks: the wire is read before and after every request;
unexpected output, a reply that disagrees with the wire, or a pulse after a latch stops the session.
Exact arguments of each run are in the manifests.

### Module self-tests
Sensor board 10 of 10 passed (after the failures below); S3 authority 9 of 9 (it has no converter, so
that test is left out). The self-tests do not exercise the monitor.

### Behaviour against the specification
Wiring: the authority's converter input followed the sensor's output (93, 942, 1818, 2668 counts at four
steps); an accepted request gave one pulse of 20.04 ms. Calibration errors ranged from -16 to +25 counts.

| Case on the boards | Observed (all as specified) |
|---|---|
| monitor off, contradicting readings | decisions unchanged |
| `observe` | `VIOLATION` reported, request carried out, no latch |
| `failsafe` | `VIOLATION`, latch, `BOUND_VIOLATED`, no pulse; later consistent readings refused too |
| latch after software restart, reset-line reset, sensor restart, monitor and guard off, path B | still refused; released by `monitor reset` |
| `adaptive` | rate raised to 752 counts/s, request refused (`MARGIN`), forgotten after restart |
| replayed reading; altered reading | `DUPLICATE`; `BAD_EV_TAG` and not observed |
| reading delivered after a newer one | refused as stale, still compared, latched |
| reading of an earlier node boot | `NOT_USED`, refused for lack of an anchor |
| one sequence number, two readings (signed on the PC with the test key) | `CLOCK`, latched |
| dip below the limit between two samples | **pulse while below the limit, nothing detected** |
| readings showing the fall withheld (3 times) | **3 pulses while below the limit, nothing detected** |

Not exercised on the boards: a failing or interrupted latch write, power removal, a bound on rising,
path A.

### Comparison runs (true rate 200, assumed 100 counts/s; 60 requests per run; error bound 32)
Each cell: unsafe starts / starts, then good requests served / offered. One run per cell. Full table:
`results/monitor_boards_s3_20261201/batch/summary.md`.

| Relay | certified age | + fail-safe monitor | + adaptive monitor | maximum age 0.5 s |
|---|---|---|---|---|
| honest | 0/38, 26/26 | 0/1, 1/29 (latched at 5 s) | 0/35, 24/25 | 0/42, 29/29 |
| hostile | 6/26, 12/12 | 0/1, 0/18 (latched at 12 s) | 2/27, 13/14 | 0/20, 15/16 |
| hostile from start | 7/15, 2/14 | 0/0, 0/15 (latched at 9 s) | 3/8, 0/10 | 0/0, 0/9 (second attempt) |
| evasive | 2/18, 11/16 | 0/13, 9/17 | 2/17, 8/14 | 0/9, 9/19 |
| evasive with resets | 0/14, 6/12 | 2/14, 8/15 | 2/11, 3/12 | 0/6, 5/15 |

20 runs, 1,200 requests, 315 pulses on the wire, each matching an accepting reply (widths 20.039 to
20.046 ms); no reply lost or contradicting the wire; no pulse after a latch. Every contradiction the
authority reported was confirmed by a separate comparison of all delivered pairs, and it missed none that
this comparison found. The smoke run before it: 12 runs, 180 requests, 65 pulses, no fault.

**Against the simulation.** The same behaviour was seen. The fail-safe monitor latched in each run under
the three relays that deliver contradicting readings, then refused everything. The adaptive monitor raised
its rate (up to 190 counts/s) and still started below the limit after its first contradiction under both
hostile relays (2 and 3 starts). Neither evasive relay was ever detected. Under the evasive relays the
monitors never acted, so the differences between rules there (0 against 2 unsafe starts) are chance
differences between single runs in real time, not effects of the monitor; in the simulation those rules
are identical. The fail-safe zeros under the other relays come from refusing everything after the latch.
The adaptive monitor has no safety guarantee. The zeros of the 0.5 s maximum age are observations for this
setup only; its margin does not ensure safety at this rate.

### Comparison runs with the assumed rate true (100 and 100 counts/s; error bound 26)
Expectations were written in `SPEC.md` before these runs. Paused by the operator after 11 runs and resumed
nine hours later after a new calibration, which gave the same bound.

| Relay | certified age | + fail-safe monitor | + adaptive monitor | maximum age 0.5 s |
|---|---|---|---|---|
| honest | 0/39, 28/28 | 0/46, 33/33 | 0/46, 33/33 | 0/39, 28/28 |
| hostile | 0/30, 20/20 | 0/30, 20/20 | 0/30, 20/20 | 0/23, 20/20 |
| hostile from start | 0/23, 4/19 | 0/23, 4/19 | 0/20, 4/21 | 0/0, 0/20 |
| evasive | 0/30, 20/20 | 0/30, 20/20 | 0/30, 20/20 | 0/23, 20/20 |
| evasive with resets | 0/30, 20/20 | 0/30, 20/20 | 0/30, 20/20 | 0/23, 20/20 |

20 runs, 1,200 requests, 575 pulses on the wire, each matching an accepting reply (20.037 to 20.046 ms); no
retry, lost reply or mismatch. **The expectations held:** no contradiction, latch or monitor refusal, and no
unsafe start under any rule; the simulation also had none in this setting. The monitored runs came close:
the largest rate any pair of readings required was 93 to 96 counts/s against the bound of 100. This rests
on ten monitored runs of 60 requests, about 52 minutes in all (23 of them under the slowest relay); it is
not a false-alarm rate. The differing pulse counts under the honest relay involve no monitor refusal; they come
from real timing. With the bound true the evasive relays have nothing to evade.

### Timing assumptions
| Assumption | Status |
|---|---|
| a sample precedes its stamp by at most 20 ms | **Assumed.** The order is verified in the source (all 15 conversions come before the stamp, `sensor_node.c`). A reply within 20 ms of the request shows the bound for that reading: 1,999 of 2,000 back-to-back reads (median 9.2 ms, longest 53.9); 224 of 225, 1,494 of 1,502 and 1,405 of 1,408 during runs (longest 55.0); 2,135 of 2,339 reads spaced 1 s apart (longest 55.1). For the others it is not shown, and no worst case was measured. |
| clock drift at most 100 ppm | **Measured once, not a bound.** Authority relative to node -18.8 ppm (standard error 0.2) over 20 minutes at room temperature, 1,170 refused requests, no pulse; node +19.2 ppm against the laptop. A first attempt delayed the wrong step, its ages reached zero, and its final figure (-18.0) is not used; its 15-minute value was -19.1. |
| sample to stamp plus check to output at most 100 ms | **Assumed in general.** The margin adds 100 ms to the certified age and no separate sampling term. (Corrected 2026-12-08: this row earlier read as check to output alone, which with the 20 ms above would have allowed 120 ms.) In the repeated ESP32-S3 batches each reading arrived within 64.6 ms of its voltage being set and each accepted request took at most 20.7 ms, together 85.3 ms. The ESP32 water-tank board runs logged no times. |

The harness evaluates the model level just before it sets the converter and reads, so a reading also lags
the model by that exchange.

### Output edges at reset
**In the three-wire setup, the authority's output wire shows two short edges at a reset through the reset
line when the sensor holds the level wire (sensor GPIO25 to S3 GPIO4) high. With that wire removed, none
were seen, and they returned when it was put back.** Widths about 8 to 13 and 2 to 3 microseconds (a commanded pulse is 20,000); no
request had been sent. First seen as an unrequested output that stopped a check; the operator chose to
record such edges (under 100 microseconds, after a requested reset) and stop on anything else.

| Condition (no request sent) | Resets | With edges |
|---|---|---|
| reset line, converter step 200 | 200 | 200 |
| reset line, converter step 0 | 50, and 34 in an earlier session | 0 |
| software restart, step 200 | 50 | 0 |
| reset line, step 200, after changing the pin initialisation | 200 | 200 (2 of them one edge) |
| software restart, step 200, after the change | 50 | 0 |
| **reset line, step 200, level wire removed** (original program) | 200 | **0** |
| reset line, step 200, level wire put back | 50 | 50 |

An earlier version of this section gave the pin initialisation (`gpio_reset_pin` enabling a pull-up) as the
likely cause, with "3 of 41 resets". **That was wrong.** The initialisation runs after a software restart
too, and replacing it changed nothing; the 3 of 41 counted mostly resets with the converter low. The change
passed all 14 behaviour checks, had no effect on the edges and was removed; the program rebuilt from the
original source is byte-identical to the one used in all other runs.

The last row was predicted in `SPEC.md` before it ran. Only the wire to GPIO4 was removed; before and after,
an accepted request gave one pulse on the actuator wire, so the missing edges are not a broken observer.
**So the connection that carries the sensor level to GPIO4 is needed for the edges. How it produces them is
not established:** coupling inside the S3 between GPIO4 and the neighbouring output GPIO5, coupling between
the two jumper wires, or another path through that connection. Putting the wire back brought the edges
back in all of 50 resets (predicted in `SPEC.md` beforehand), so nothing else that changed in between
explains the difference.

Consequences. The signed-node path used by every monitor comparison does not read GPIO4, so the wire can be
left out for it; path B reads GPIO4 and would need it, with a different pin, wiring or filter, and a new
test. The comparisons above ran with the wire in place; resets through the reset line occurred only at the
start of a session and after a fault, never inside a counted run. Whatever the wiring, a load that reacts to
microsecond edges should have its own pull-down or filter, checked on the final hardware. The observer may
miss shorter edges.

### Failures
Details and logs: `results/hardware/monitor_20261130/FAILURES.md`.
- Sensor board, one USB port: reset loop when its radio started; passed all tests after a cable change.
- Original authority board: one flash stopped at 44% ("chip stopped responding"); after the cable change it
  reset in a loop at radio start. Cause not established (a weak supply is plausible). Replaced by the S3.
- S3 serial port: "Access is denied" twice, once in the reset test (resumed in blocks of five) and once in
  a comparison run (retried once from the start; the failed attempt is logged and not counted).
- The first drift measurement was designed wrongly, as described above.

### What this supports
The monitor-enabled firmware builds, flashes and runs on these two boards, and in the cases listed its
decisions, latch and refusals matched the specification, with every commanded pulse confirmed on the wire.
That supports an **embedded implementation on an ESP32-S3 authority with an ESP32 sensor node, checked
with an imposed level**, with the reset edges in the three-wire setup as a known exception, and no false contradiction in one run
per cell with the assumed rate true. It does not show: the same on an original ESP32 authority; the 20 ms,
100 ppm or 100 ms assumptions as bounds; behaviour over temperature or power removal; a false-alarm rate or
a rate of unsafe starts (one run per cell); safety when the rate bound is false; anything about a physical
plant.

## Repeated board runs of the monitor comparison (2026-12-02 to 12-03)
ESP32-S3 authority, ESP32 sensor node. Data: `results/monitor_boards_s3_20261202/` (`batch10`: twice the
assumed rate, five runs per cell, 100 runs; `batch10_true`: true rate, three runs per cell, 60 runs). Runs with
an unsafe start:

| Rule | Honest (of 5) | Hostile and hostile from start (of 10) | Both evasive relays (of 10) | True rate (of 15) |
|---|---|---|---|---|
| Certified age | 0 | 10 | 8 | 0 |
| Fail-safe monitor | 0 | 5 | 9 | 0 |
| Adaptive monitor | 0 | 9 | 8 | 0 |
| Maximum age 0.5 s | 0 | 0 | 0 | 0 |

Pulses on the wire equalled pulses in the firmware in every run (1,670 and 1,490). Highest rate required by a
pair at the true rate: 97 counts/s against 100. Maximum age 0.5 s with a relay hostile from the start served no
request. Two runs were repeated after a serial fault; the second batch was resumed after a USB cable was moved.

