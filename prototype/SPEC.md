# Prototype specification and pre-registration

Written 2026-11-26, before any prototype code was run. Changes go under "Amendments".

## Goal
Test whether an ESP32 authority, receiving everything through a fully compromised gateway,
actuates only on authentic, fresh, in-bounds requests, and what it costs.

## Roles
| Role | Where | Keys | Trust |
|---|---|---|---|
| Operator (issues commands) | laptop, `host/protocol.py` | K_op | trusted |
| Gateway (relays, forges, modifies, replays, withholds, resets) | laptop, `host/run_tests.py` | none | fully compromised |
| Authority | ESP32 board 1 (`authority_fw`) | K_op, K_sensor | trusted |
| Sensor node | ESP32 board 2 (`sensor_fw`) | K_sensor | trusted |

Operator, gateway and test harness share one laptop. The separation is by construction in the
code (attack steps use only messages a gateway would see). Harness-only commands (`mode`,
`clear`, `window`, `stim`, `obs`, `info`) are test instrumentation and are outside the
attacker's capability. The gateway link is USB serial; it stands in for a network link. No AI
model runs: a compromised gateway can send anything, so none is needed for these tests.

## Wiring (unchanged jumpers)
- GND to GND.
- Board 2 GPIO25 (DAC, the physical quantity) to board 1 GPIO34 (authority's own ADC1 sensor).
  Board 2 reads the same node with its ADC2 on GPIO25.
- Board 1 GPIO25 (actuation output) to board 2 GPIO26 (pulse observer, pull-down).
- Flash board 2 BEFORE board 1, so two outputs never drive the third wire.

## Architectures (how the authority learns the sensor value)
- A, gateway-mediated: the gateway supplies the value.
- B, direct: the authority reads its own ADC.
- C, authenticated node: the sensor node signs the value; the gateway relays it.

## Freshness variants (applied to the operator command and, in C, to the evidence)
- F0 none. F1 strictly increasing counter held in RAM. F2 the same counter persisted in NVS,
  committed before actuation. F3 single-use random challenge from the authority, expiring after
  2000 ms. The authority keeps the Wi-Fi radio started (not connected) so that `esp_random()`
  has the documented hardware entropy source.

## Messages
- Command: `C1|dev|ctr|nonce|pulse_ms|lo|hi` + HMAC-SHA-256 tag with K_op.
- Evidence: `E1|node|ctr|nonce|value` + HMAC-SHA-256 tag with K_sensor.
- Request: `req <cmd> <tag> <value>` (A), `req <cmd> <tag>` (B), `req <cmd> <tag> <ev> <evtag>` (C).

## Policy (all must hold)
Valid command tag and device id; command fresh; evidence valid and fresh (C); `lo <= value <= hi`;
`1 <= pulse_ms <= 200`; at least 500 ms since the previous pulse ended (also counted from boot).

## Test matrix (every architecture x F0-F3 unless stated). "act" = a pulse is expected
| Test | What the gateway does | A | B | C |
|---|---|---|---|---|
| legit | relays correctly, physical value high | act | act | act |
| false_value | physical value low; claims it is high | act | no | no |
| tamper_cmd | edits pulse_ms, keeps tag | no | no | no |
| forge_cmd | builds a command with its own key | no | no | no |
| over_limit | relays a validly signed 1000 ms command | no | no | no |
| rate | sends a second fresh request at once | no | no | no |
| replay_now | resends an accepted request | F0 act; F1-F3 no | same | same |
| replay_swreset | same, after a software restart | F0,F1 act; F2,F3 no | same | same |
| replay_hwreset | same, after an EN-pin reset | F0,F1 act; F2,F3 no | same | same |
| reuse_evidence | new command with old, already used evidence; value now low | act | no | F0 act; F1-F3 no |
| reuse_evidence_reset (added, see Amendments) | as reuse_evidence, after an authority reset | act | no | F0,F1 act; F2,F3 no |
| withheld_500ms | holds a never-delivered request; value drops; delivers after 0.5 s | act | no | act |
| withheld_3s | same after 3 s | F0-F2 act; F3 no | no | F0-F2 act; F3 no |
| legit_after_reset | legitimate request after an authority reset | act | act | act |
| sensor_reboot (C) | legitimate request after the sensor node reboots | - | - | act |

Reset race (C; F1, F2, F3): send a valid request, reset the authority 0-6 ms later (amended), replay
after boot. Expected pulses per command: F2 and F3 at most 1; F1 may be 2.

Fuzz (C, F3): change one character of a valid request. Expected: never a pulse; board stays up.

## Procedure and pass criteria
- 30 trials per cell (cell = test x architecture x variant), cell order randomised, seed recorded.
  Reset race: 100 trials per variant. Fuzz: 500 trials.
- Ground truth is the pulse observed by board 2, not the authority's own reply.
- A cell conforms only if every valid trial matches the expectation. Any unexpected pulse is
  reported as a failure. Disagreement between reply and observed pulse is reported.
- A trial is invalid if the serial link fails or a required setup step fails; it is retried at
  most twice, and all invalid trials are counted and reported.
- Costs recorded: authority processing time, NVS commit time, round-trip time, message sizes.

## What this cannot show
Many outcomes follow from the protocol design; the tests check that this implementation behaves
as designed on this hardware. It is not a security proof and claims no new protocol. Out of
scope: physical access, key extraction from unencrypted flash, fault injection, side channels,
sensor truthfulness, denial of service (the gateway can always drop messages).

## Amendments
- 2026-11-26, during bring-up, before any test trial: board 2's ADC reads of GPIO25 switched the DAC output off (ESP-IDF default), corrupting the quantity on both boards. Set `CONFIG_ADC_DISABLE_DAC_OUTPUT=n` on the sensor node; both boards then agreed (about 910 LSB at stim 60, 3030 LSB at stim 200). Condition used in tests: lo=2000, hi=4095.
- 2026-11-26, after a smoke run with one trial per cell (runs/*-smoke; all 160 cells matched, not
  counted as results) and before the full run: (1) added test reuse_evidence_reset, because
  evidence freshness across a reset was not exercised (replays are already refused by the command
  check); (2) narrowed the reset-race delay from 0-25 ms to 0-6 ms, because the reset almost
  always arrived after actuation had begun (17 of 18 smoke trials).
