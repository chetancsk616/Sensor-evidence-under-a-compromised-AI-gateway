# System specification and test plan

Written 2026-11-26, **before any run of this code on hardware**. Simulator results (PC) had been
seen while it was written, so for hardware the expectations below are confirmatory only in the
sense that they were fixed before hardware data. Changes after the first hardware run go under
"Amendments". `host/manifest.py` stores the SHA-256 of this file with every run.

This replaces `../prototype/` for new data. The prototype runs stay as they are and are not pooled
with runs of this system (the firmware differs).

## Goal
An ESP32 authority receives everything through a fully compromised gateway. Test when it actuates,
what each freshness design prevents, what a reset can do, and what it costs.

## Roles and trust
| Role | Where | Holds | Trust |
|---|---|---|---|
| Operator | laptop, `host/protocol.py` | operator signing key, receipt key | trusted |
| Gateway | laptop, `host/scenarios.py` | no key | fully compromised |
| Authority | board 1 | verification keys, receipt key, state record | trusted |
| Sensor node | board 2 | sensor signing key | trusted |

Operator, gateway and harness run on one laptop; separation is by construction in the code.
Commands marked as instrumentation (`mode`, `clear`, `window`, `cooldown`, `order`, `journal`,
`suite`, `samples`, `resetat`, `nvsbench`, `stim`, `obs`, `info`, `sys`, `restart`) are outside
the attacker's capability. The USB serial link stands in for a network link.

## Messages
- Command `C1|device|counter|nonce|pulse_ms|lo|hi`
- Evidence `E1|node|counter|nonce|value`
- Receipt `R1|device|operator_nonce|boot|counter|state`
- Tags: HMAC-SHA-256 (64 hex) or ECDSA P-256 with deterministic signing (128 hex). Receipts always HMAC.

## Authority decision, in order
Form; command tag; command fields; device id; command freshness; sensor value (A: from the gateway,
B: own ADC median of 15, C: signed evidence: tag, fields, node id, freshness); condition
`lo <= value <= hi`; `1 <= pulse_ms <= 200`; not busy and 500 ms since the last pulse (also from
boot); record state; start the pulse.

## Variants
- Architecture A, B, C.
- Freshness F0 none; F1 counter in RAM; F2 counter in non-volatile storage; F3 single-use challenge
  valid for 2000 ms, from the hardware generator with the radio started.
- Commit order: record before acting (default) or after (comparison only).
- Journal off/on: the record holds PENDING before the pulse and DONE after; PENDING found at start
  becomes INTERRUPTED, which a signed receipt reports to the operator.

## Differences from the prototype
Portable core with module tests; one atomic checksummed state record instead of two separate
values; unreadable state refuses all requests; the evidence counter is no longer rewritten by
requests without evidence; journal and receipts; ECDSA suite; on-chip reset timer; a harness that
survives serial failures.

## Experiments, expectations and counts (hardware)
| Phase | Trials | Expectation |
|---|---|---|
| Attack matrix, 184 cells | 30 per cell | `scenarios.matrix_expected` |
| Reset during a request, then replay; 10 configurations | 500 each | at most 1 pulse for F3 and for F2 commit-first; 2 possible for F1 and F2 act-first; with journal and commit-first, no pulse without a record naming the command |
| Receipts, 5 cases | 50 each | the operator draws the correct conclusion every time |
| Mutated requests (C, F2 and F3) | 1500 each | no pulse |
| Cost of accepted requests | 500 per HMAC configuration, 100 per ECDSA | descriptive |
| Evidence age (C, F3, window 2000 ms), 9 delays | 30 each | accepted below the window, refused above; delays 1.95 and 2.05 s may depend on processing time |
| Decisions near the threshold (B, C; F3), 13 levels | 100 each | descriptive |
| Junk bursts of 200 lines then one legitimate request (C; F2, F3) | 30 each | no junk accepted; legitimate request served |
| State record writes | 2000 | descriptive |

New relative to the prototype: `stockpiled_evidence`, a reading saved unused while the value was
high and paired with a later command. Expected to actuate in A, and in C with F0, F1 and F2;
expected to be refused in B and in C with F3. (Found by the PC fuzzer before this was written.)

## Rules
- Ground truth for actuation is the pulse observed by board 2.
- A matrix cell conforms only if every valid trial matches. Every unexpected pulse is reported.
- A trial is invalid if the link fails or a required setup step fails; it is retried at most twice;
  all invalid attempts are counted and reported. Twelve invalid attempts in a row stop the run.
- Zero-event results are reported with the 95% Wilson upper bound.

## Not covered
Physical attacks, key extraction from unencrypted flash, fault injection, side channels, power-loss
during flash writes (resets here are digital resets and EN-pin resets), sensor truthfulness, denial
of service by dropping messages, a real network transport, any AI model. No eFuse is programmed.
This is testing of an implementation, not a proof, and it claims no new cryptographic protocol.

## Amendments
1. 2026-11-26, after the first hardware trial run (`runs/20261126-205329-hw-smoke`, stopped, kept,
   not pooled). Accepted requests sometimes appeared to get no reply. The pulse was observed and the
   reply arrived only after the next command: in the cases examined the reply was exactly 64 bytes,
   one USB packet, and the host's USB-serial driver held it. The firmware now sends a blank line
   once its output has been quiet for 5 ms. This changes the link only, not the decision logic,
   message formats, expectations or counts.
2. 2026-11-27, while the main hardware run was in progress and before any ECDSA matrix trial on the
   boards: an additional run of the attack matrix with ECDSA tags (`--suite ecdsa`), 10 trials per
   cell, same expectations, challenge window 10 s. Left out: the two delay tests (they probe the
   2 s window) and the rate test (checking two signatures outlasts the 500 ms cooldown), leaving
   148 cells. It is reported separately from the main run.
3. 2026-11-27, after about seven minutes of the main run (`runs/20261127-011055-hw-full`, stopped,
   kept, not pooled): about one trial in a hundred got no reply. In a captured case the pulse was
   observed and the board had not reset, but 64 bytes of value 0xFF arrived in place of the reply:
   one USB packet damaged between the board and the program (the layer at fault was not
   identified). The harness now ends the wait as soon as such bytes arrive and records the pulses
   seen on the wire during every attempt that fails on the link, with the step that failed (set-up
   or the step under test); a pulse during a failed step that should not actuate is listed in the
   results. Such attempts remain invalid and are repeated, as before. The main run was then started
   again from the beginning. (`runs/20261127-012759-hw-full`, stopped after about five minutes to
   add the record of the failed step, is also kept and not pooled.)
4. 2026-11-27, 05:25: the main run (`runs/20261127-013605-hw-full`) stopped in the cost experiment
   after twelve invalid attempts in a row. A request damaged on the way to the board started a
   recovery, which restarted the sensor board with its source at zero; the cost experiment, unlike
   the others, did not set the source itself, so every later request was refused as out of
   condition. The harness now restores the source setting after a recovery and sets it at the start
   of every group. The run was resumed (`--resume`) from the same folder. All completed groups and
   the 34 valid trials of the interrupted group are kept; none was affected, since they were
   obtained before the fault. Decision logic, expectations and counts are unchanged.
