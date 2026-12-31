# Failures during the 2026-11-30 monitor hardware session

## 1. Sensor board (COM6, 8c:94:df:93:d2:24): self-test reset loop

- Step: flash `firmware/selftest` to board 2 (flash verified), then `host/selftest.py`.
- Seen: no `SELFTEST,done` within 60 s. The board restarted about once every 1.4 s (7 boots in 10 s).
- Each cycle passed nine tests (hmac, ecdsa, state codec, store, oversize, boot counter, pulse width,
  second start while busy, ADC follows DAC) and reset after them, in the radio random-number test.
- ROM message: `rst:0x3 (SW_RESET)`. No panic or assertion text. Brownout detector enabled (level 0,
  interrupt driven, which resets in software).
- Likely cause, **not confirmed**: supply dip when the radio starts. The same test passed on this board on
  2026-11-26.
- The sensor application does not start the radio.
- Action: stopped. At about the time of diagnosis the board was parked in its ROM loader (`esptool chip_id
  --after no_reset`), after which it sent nothing for 4 s. Nothing else was flashed; board 1 was untouched.
- Files: `flash_selftest_board2.*`, `selftest_board2_resetloop_460800.bin`, `..._115200.bin`,
  `park_board2_in_loader.log`.
- Operator's decision: continue, with the radio test counted as failed on this board.

## 2. Authority board (COM15, 30:76:f5:93:6b:1c): flashing failed

- Step: flash `firmware/selftest` to board 1 at 460800 baud.
- Seen: MAC confirmed; bootloader written and verified; the application write stopped at 44% with
  `A fatal error occurred: The chip stopped responding.` No self-test ran on this board.
- Afterwards: COM15 still listed by Windows; the board sent nothing in 5 s at 115200 and at 460800 baud.
- State: the application on board 1 is incomplete, so it cannot run until flashed again. The state (NVS)
  region was not written.
- Both adapters sit directly on the laptop's root hub (ports 2 and 6); laptop on mains power.
- Cause unknown. A weak cable or supply would explain both failures; not confirmed.
- Action: stopped (serial fault). No retry yet.
- Files: `flash_selftest_board1.console.log`, `flash_selftest_board1_FAILED.build.log`,
  `board1_after_failed_flash_*.bin`.
- Operator's action: cables or ports changed (2026-12-01).

## 3. After the change: ports and results

Windows port numbers changed; identity was re-read from each chip: sensor 8c:94:df:93:d2:24 on COM6,
now on root-hub port 6; authority 30:76:f5:93:6b:1c on COM18, now on root-hub port 2.

- Sensor board, port 6: self-test rerun, **10 of 10 passed**, including the radio test
  (`selftest_board2_retry.*`).
- Authority board, port 2: flash verified; self-test **failed**: nine tests passed, then the board reset
  when the radio test would start, repeatedly (`rst:0x3`, 6 resets in 8 s). While looping it drove its
  actuator output with the self-test pulses and analogue voltage (isolated test wire only). Parked in the
  ROM loader; quiet afterwards. No `selftest_board1.json` was produced.
- Pattern: the radio start has failed on whichever board was on root-hub port 2 (sensor on 11-30,
  authority on 12-01), and passed on port 6. This suggests a weak port or the cable used there; not
  measured. The authority application needs the radio, so it cannot be run in this state.

## 4. Board change (operator, 2026-12-01)

The operator replaced the authority board with an ESP32-S3 (chip revision 0.2, 8 MB flash, 2 MB PSRAM,
MAC b4:3a:45:3f:b5:3c, seen on its native USB port as COM8). The sensor board is unchanged (ESP32,
8c:94:df:93:d2:24, COM6). The S3 has no DAC, so it can only be the authority.

Changes to run it (not yet flashed when written; flashed and run afterwards, see sections 5 to 7): pin settings behind chip checks (actuator GPIO5, sense input GPIO4;
the converter self-test left out), `sdkconfig.s3.defaults`, `build_s3.ps1`. Console stays on UART0, so
the board's UART bridge port is needed. Both S3 apps and all ESP32 apps compile. No eFuse is touched.
Results from this point are for an ESP32-S3 authority and are not the same platform as earlier board runs.

## 5. With the S3 (2026-12-01)

- Self-tests: sensor 10 of 10 (`selftest_board2_rewired.*`), S3 9 of 9 (`selftest_s3.*`).
- COM12 "Access is denied" (twice): during the reset-line trials at 09:44, resumed in blocks of five with
  pauses; and at 11:26 during the run "maximum age 0.5 s, hostile from start", retried once successfully.
- Unrequested output edges after reset-line resets (3 times, 2 to 9 us): see `control/RESULTS.md`.
- First drift measurement flawed (anchor timing); repeated.

## 6. Second session (2026-12-01 evening to 12-02)

No serial fault and no reset loop. The reset-edge fix was tried (`flash_app_authority_s3_pinfix.*`), had no
effect, and the original source was flashed again (`flash_app_authority_s3_restored.*`).

## 7. Level wire removed (2026-12-02)

Operator removed sensor GPIO25 to S3 GPIO4. 200 reset-line resets at converter step 200: no edge. See
`control/RESULTS.md`. The wire was put back later the same night: edges returned in 50 of 50 resets.
