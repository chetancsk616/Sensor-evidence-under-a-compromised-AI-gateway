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

## Rate monitor (`ratemon.c`, added by amendment 4)
**Input.** Only fields the node signed: node identifier, boot number, sequence number, reading and node
time. The tag and the identifier are verified first; no time supplied by the relay is used. Every such
reading with a node time is offered, whether or not the request carrying it is then accepted, provided
the guard is on and the operator command passed the checks that come before the evidence check.

**Rule.** For two readings of one node boot, the earlier r_i at node time t_i, the later r_j at t_j,

    D = (t_j - t_i) + 1 ms + sample_ms          dt_max = D + ceil(D rho / (1 - rho))
    contradiction  <=>  (r_i - r_j - 2e) * 1000 > v * dt_max          (v in counts/s, times in ms)

sample_ms bounds how long a sample precedes its time stamp, so dt_max is the longest true time between
the samples. With a bound w on rising (w > 0) the same test is applied to r_j - r_i with w. With w = 0
the quantity may rise at any speed (here a refill) and a rise is not tested; with w = v the rule is
|r_i - r_j| <= v dt_max + 2e. Integer arithmetic only.

**History.** Each new reading is compared with every retained reading and with the one delivered just
before it. 16 readings are retained, at least 500 ms of node time apart, the oldest node time dropped
first. Pairs outside this history are not compared. It is held in memory: empty after an authority
restart or a change of configuration.

| Case | Result | Compared |
|---|---|---|
| nothing held (first reading, after restart or reconfiguration) | `FIRST` | no |
| the same reading again (replay) | `DUPLICATE` | - |
| older sequence number, delivered later (reordering, delay) | by the node's order | yes |
| reading of an older node boot | `NOT_USED` | never |
| reading of a newer node boot | `FIRST`, history dropped | never across boots |
| one sequence number with two contents, or node time running against the sequence (includes a wrap of either) | `CLOCK` | contradiction |
| invalid tag, other node, no node time | not offered | no |
| contradiction of the rate or error bound | `VIOLATION` | |

The 32-bit sequence number and boot number are not expected to wrap within a device's life; a wrap of
the sequence within a boot would be reported as `CLOCK`; a wrapped boot number would look old and be
ignored (`NOT_USED`) until the authority restarted.

**Policies** (`monitor <mode> <sample_ms>`; the monitor runs only with the guard on):
- `observe`: report; decisions unchanged.
- `failsafe` (the strict policy): the first `VIOLATION` or `CLOCK` sets a latch in storage. Every request
  to actuate is then refused (`BOUND_VIOLATED`), whatever the architecture, guard or monitor mode,
  across restarts of both boards, until the console command `monitor reset` (`clear`, which erases all
  stored state for the test harness, also removes it). The operator should reset only after the cause is removed or a separately justified bound installed. The observed
  rate is never installed as the bound. If the write of the latch fails it is retried; a reset before a
  successful write loses it.
- `adaptive` (empirical, **no safety guarantee**): the guard uses the larger of the configured bound and
  the smallest rate that the compared pairs require. Motion that no compared pair shows is not covered;
  the raised value is forgotten at a restart or reconfiguration; `CLOCK` still sets the latch.

**What it can and cannot show.** A contradiction shows that at least one of these is false: the rate
bound, the error bound, the node's honesty, its time stamps (sample_ms), the drift bound. No
contradiction shows nothing: motion between two samples is unseen, and the relay chooses which readings
arrive. The monitor adds no safety guarantee to the guard; the guard's guarantee still rests on the rate
bound being true. `monitor reset`, `clear`, `guard` and `monitor` are unauthenticated console commands
in this prototype: it is assumed that the relay cannot issue them. A deployment must enforce this.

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
3. 2026-11-29, after all earlier results and before any run of the new rule. A related-work check found
   the age limit in TESLA's time synchronisation (RFC 4082, section 3.3.1) and a check of data age
   against a fixed maximum in CIP Safety. The comparison that was missing is added: stored counter with
   a **fixed maximum age** A (a reading not proven that recent is refused, `TOO_OLD`; the margin is
   sized for A), A = 0.5, 2, 5 and 10 s, against the stored counter with certified age, with the same
   anchors, relays, seeds and settings. Simulation: 100 runs per cell in all four settings. Boards:
   A = 2 and 5 s and the certified age again, one run per relay, in one session. Expected: (a) no start
   below the limit with a fixed maximum age where the rate assumption holds; (b) the certified age
   serves at least as many legitimate requests as every A in every cell, since under the same anchor it
   accepts whatever the fixed rule accepts (this follows from arithmetic and checks the code, it is not
   a finding); (c) a small A loses requests under the slow and all-delayed relays and a large A loses
   requests near the limit, so no single A matches the certified age under all relays. The size of the
   differences is not known beforehand.
4. 2026-11-30, after all earlier results and before any run with the rate monitor. **Simulation only**
   (the boards are not connected). Question: how often does the monitor find that the configured bound is
   too low, how late, and what do its two responses cost and prevent?
   *Settings* (v true, v assumed): (100, 100), (200, 200), (50, 50), (200, 100); 100 runs of 80 requests
   per cell; plant, jitter and relay seeds as before. sample_ms = 5 (on the virtual clock a sample and
   its stamp are simultaneous), e = 21, rho = 100 ppm, rising not bounded (refills).
   *Configurations*, stored counter: certified age; certified age with fail-safe monitor; certified age
   with adaptive monitor; maximum age 0.5 s; maximum age 0.5 s with fail-safe monitor; maximum age 2, 5
   and 10 s.
   *Relays*: the four above, and two that know the bounds: **evasive** (the hostile relay, which also
   drops every reading, anchor or not, that contradicts the configured bound against any reading it has
   delivered since the authority last started) and **evasive with resets** (instead of dropping it,
   restarts the authority, which empties the monitor's history, and then delivers it). Their seeds are
   the hostile relay's, so a run is identical to the hostile run until the first such step. A latch is
   never reset within a run.
   *Measures*: pump starts below the limit; good requests served (a withheld request counts as offered,
   not served); runs with a contradiction and the time from the first plant segment faster than the
   assumed bound to it; starts below the limit before and after it; contradictions where the bound holds
   (false alarms); `BOUND_VIOLATED` refusals; readings withheld; relay restarts; the adaptive bound
   reached. The monitor is checked against a comparison of all pairs written separately in Python: every
   contradiction it reports must be supported, and those it misses are counted. Cost: state size and a
   timing on the PC only; no cost on the ESP32 can be reported.
   *Expected*: (a) where the true rate does not exceed the assumed one: no contradiction in any run, and
   each monitored configuration gives the same decisions as its unmonitored one; (b) no pump start after
   a latch; (c) (200, 100), relays honest, slow, hostile: the fail-safe monitor gives fewer starts below
   the limit than certified age alone but not necessarily none (starts before detection), and serves far
   fewer requests, since the latch holds for the rest of the run; (d) evasive relay: no contradiction
   reaches the authority, and monitored configurations equal unmonitored ones, starts below the limit
   included; (e) evasive with resets: size of effect not known; the monitor gives no protection that can
   be relied on; (f) adaptive: starts below the limit remain, more requests served than fail-safe, its
   bound never above the true rate; (g) certified age reproduces the runs of amendment 3 exactly on the
   four earlier relays.

## Hardware notes
**2026-12-01 (rate monitor on boards).** Results: `RESULTS.md`, last section.
- Authority: ESP32-S3 (actuator GPIO5, input GPIO4), because the original authority board failed to flash
  and then reset when its radio started. Sensor node: the original ESP32. Monitor and decision code as
  specified above; only pin numbers and build settings differ.
- Observed behaviour matched the table of cases and the three policies in the cases checked, with pulses
  counted on the actuator wire.
- **Deviation from the actuator semantics:** edges of 2 to 9 microseconds on the output after 3 of 41 watched
  reset-line resets, with no request. Likely the pin initialisation (`gpio_reset_pin` enables a pull-up
  before the pin is driven low); not confirmed and not changed.
- sample_ms = 20 on the boards is **not established**: the order of sampling and stamping is verified in
  the source, and most but not all read round trips were within 20 ms (longest 55 ms).
- Drift: one 20-minute measurement gave -18.8 ppm (authority relative to node). The 100 ppm drift bound
  and the 100 ms check-to-output time remain assumptions.
- Procedure agreed with the operator during the session: after a failure, test in smaller parts with
  pauses; retry a part or run once after a serial fault; record reset edges under 100 microseconds and
  stop on any other unrequested output or any disagreement between reply and wire.
- Not run on boards in that session (the true rate and repeated runs followed later, see below): settings
  where the assumed rate holds, more than one run per cell, failing latch
  writes, power removal. The expectations of amendment 4 concern the simulation; none were registered
  before these board runs.

**2026-12-01, second board session, written before its runs** (12:44). Same boards, wiring and monitor
firmware as the first session.
1. Comparison with the assumed rate true: true and assumed 100 counts/s, otherwise as the first comparison
   (four rules, five relays, one run each, 60 requests). Expected: no contradiction reported and no latch in
   any run; monitored rules refuse nothing for the monitor's sake; no start below the limit under any rule.
   A false contradiction is possible if the unverified 20 ms allowance or the calibrated error bound is
   wrong; it is to be reported, not tuned away.
2. Output edges at reset: change `bsp_actuator_init` so that the pin is driven low without a pull-up in
   between. Before the change and after it, 200 reset-line resets each, no request sent, with the converter
   at the same step. Expected: edges in some trials before, none after. If the unchanged firmware shows
   none, the test says nothing about the fix. After the change the behaviour checks are run again.

**Outcome of the second session (2026-12-02).**
1. Held: 20 runs, no contradiction, latch or monitor refusal, no start below the limit. The largest rate a
   pair required in a monitored run was 96 counts/s against 100. The comparison was paused after 11 runs
   and resumed nine hours later.
2. **Not as expected.** Edges in 200 of 200 resets before the change and in 200 of 200 after it; none in 50
   resets with the converter at step 0 and none in 50 software restarts. The pin initialisation named in the
   first note as the likely cause is **not** the cause. The change passed all behaviour checks, was removed,
   and the original program was flashed again. The deviation stands, its cause unknown; coupling from the
   driven neighbouring input pin is a guess that has not been tested.

**2026-12-02, third board test, written before its run** (00:16). The operator removed only the wire from sensor
GPIO25 to the S3 input GPIO4; ground and actuator wire stay (checked: the input no longer follows the
converter; an accepted request gives one pulse on the wire). Original program. 200 reset-line resets at
converter step 200, no request sent. Expected if the removed wire carries the cause: no edges (against 200
of 200 with it). If the edges stay, the wire is not needed for them, and the guess is wrong.

**Outcome of the third board test.** As expected: no edge in 200 resets, against 200 of 200 (twice) with the
wire. The wire's connection is needed for the edges; the mechanism is not established. The output wire
worked before and after.

**2026-12-02, fourth board test, written before its run** (00:27). The operator reconnected the wire from sensor
GPIO25 to S3 GPIO4 (checked: the input follows the converter again). Original program. 50 reset-line resets at
converter step 200, no request sent. Expected: edges in all or nearly all. If they do not return, something
else changed between the tests and the finding about the wire is not secured.

**Outcome of the fourth board test.** As expected: edges in 50 of 50 resets with the wire back. The sequence
with, without, with the wire gave 200 of 200, 0 of 200 and 50 of 50.

**2026-12-02 to 12-03, repeated board runs (no expectations were written before them).** Four rules and five
relays, 60 requests per run: five runs per cell at twice the assumed rate (100 runs), then three per cell at the
true rate (60 runs). Results: `RESULTS.md`, last section. Ten runs per cell had been started; the number was cut
to five and three during the first batch to save bench time. Two runs of the first batch were repeated after a
serial fault. The second batch stopped when a USB cable was moved; after the 14-part check passed it was resumed.
Only completed runs are counted.
