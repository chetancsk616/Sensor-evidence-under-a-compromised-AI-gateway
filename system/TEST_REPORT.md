# Test report, module by module (2026-11-26 and 27)

Sections 1 to 6 are **PC results**: they test the firmware logic and the laptop tools, not the
boards. Section 7 is from the boards.

## 1. Firmware modules (C, gcc 13 in Ubuntu)
Each module was run twice: with coverage, and under AddressSanitizer with
UndefinedBehaviorSanitizer. No failures. Production sources compile with warnings as errors.

| Module | Cases | Checks | Line coverage |
|---|---|---|---|
| Parsing and encoding (`codec`) | 8 | 59 | 100% |
| Messages (`msg`) | 5 | 39 | 100% |
| State record (`state`) | 4 | 297 | 100% |
| Freshness (`freshness`) | 4 | 16 | 100% |
| Policy (`policy`) | 4 | 20 | 100% |
| Signatures and keys (`suite`, `keyring`) | 6 | 111 | 98.3%, 100% |
| Authority pipeline (`authority`, `shell`) | 17 | 352 | 98.5%, 99.2% |
| Sensor node (`sensor_node`) | 4 | 100 | 100% |
| Reset injection (444 reset points, 36 configurations) | 6 | 2,461 | (integration) |

Raw output: `results/pc/`.

## 2. Fuzzing
1,185,335 mutated requests and 493,073 random console lines under the sanitizers: no crash, and no
pulse from any input except the recombinations of genuine parts that the design permits (finding 1).

## 3. Exhaustive exploration of the compiled code
48 configurations, 42,098 states, 421,572 transitions, within 2 commands, 2 pieces of evidence,
2 challenges and 2 resets. The verdicts agree with the separately written abstract model in 80 of
80 comparisons. Details and shortest counterexamples: `results/exploration/exploration.md`.

## 4. Laptop tools (Python, Windows)
20 tests pass: signing and receipts, serial failure and reconnection, retry and resume, analysis.

## 5. Integration on the simulator
24,000 trials, none invalid. All 184 attack-matrix cells matched their expectations.

## 6. Firmware build (ESP-IDF 5.3.1)
Authority, sensor and on-chip self-test applications build with no warnings from project files.
Flashed and run on 2026-11-26 (section 7).

## Findings so far
1. **Saved sensor readings can be used later (design C, F0 to F2).** Counters stop a reading being
   used twice but do not tie it to a command or a time. A gateway can save a reading taken while the
   value was high and pair it with a later command. The fuzzer found this; it is now a named test.
   The challenge design (F3) refuses it.
2. **A fresh check is not a current value.** Even with F3, the value can change between the reading
   and the decision, within the 2 s window. Only direct sensing (B) avoided this in the exploration.
3. **Reset behaviour depends on order.** Recording before acting, with F2 or F3, gave at most one
   pulse per command; F1, or F2 recording after acting, gave two.
4. **A lost command can be made visible.** Recording before acting can consume a command without
   running it. With the journal on, no unreported loss was found within the bounds. "Interrupted"
   means the pulse may or may not have happened.

## Defects found in the earlier prototype
- The two stored counters were written separately; they are now one checksummed record.
- Requests in designs A and B overwrote the stored evidence counter with zero. The earlier matrix
  cleared state between cells and kept one design per cell, so it did not exercise this.
- A serial-port error ended the whole test run (at step 91 of 176).

## 7. On the boards (authority COM15, sensor COM6)
- On-chip module tests: 10 of 10 pass on each board (`results/hardware/selftest_board*`).
- Trial run (a few trials of every experiment, `runs/20261127-010341-hw-smoke`): 380 valid, 0 invalid,
  all 184 matrix cells as expected.
- Two earlier hardware runs were stopped, kept and excluded (SPEC.md, amendments 1 and 3):
  `20261126-205329-hw-smoke` (replies of exactly 64 bytes held by the host; firmware fixed) and
  `20261127-011055-hw-full` (damaged reply packets, about 1 in 100; harness now detects them).
- Main run (`runs/20261127-013605-hw-full`, 2026-11-27): 24,001 valid trials, 84 invalid attempts
  repeated (60 damaged replies, 21 in the interrupted cost experiment, 3 without an answer). No pulse
  during a failed attempt at a step that should not actuate.
  - Attack matrix: 184 cells, 5,520 trials, all as expected.
  - Reset trials: 5,000; none above its allowed maximum. Two pulses in 766 of 2,000 trials with the
    memory counter or recording after acting under a stored counter; none in 3,000 otherwise.
  - Receipts 250 of 250; 3,000 mutated requests and 12,000 junk lines, none accepted.
  - Median processing 0.46 to 5.53 ms (HMAC), 244 to 491 ms (ECDSA); flash writes up to 68 ms.
  - Challenge window 2 s: all accepted up to 1.8 s added delay, 22/30 at 1.95 s, none from 2.05 s.
- ECDSA matrix (`runs/20261127-084421-hw-ecdsa`): 148 cells, 1,480 trials, all as expected;
  12 damaged replies repeated.
- The main run stopped once (SPEC.md, amendment 4) and was resumed.
- All PC tests were run again on the final code on 2026-11-27 and passed.

## Defects found by running on hardware
- The build script passed the serial port after the flash action.
- 64-byte replies held by the USB-serial driver.
- Damaged reply packets (0xFF) on the link; cause not identified.
- The test program left the sensor source at zero after a recovery, in the cost experiment.
- Requests sent during a journal write sometimes arrived garbled (refused). Likely lost serial
  bytes during flash operations; not verified. The firmware has not been changed for this.

## Not yet done
Power-loss tests and tests with physical sensors.
