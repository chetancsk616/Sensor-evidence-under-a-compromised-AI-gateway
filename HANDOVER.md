# HANDOVER

State of the project at 2026-12-23. Everything below was checked against the files in this folder unless it says
"not run" or "not checked". Nothing has been committed since `69880d1`; `git status` shows about 78 changed or
untracked entries (the work of the last weeks is all uncommitted). `paper/` and `paper_v2/` are local only and
git-ignored on purpose.

## 1. What this is

An experimental study of one question: a microcontroller that drives an actuator receives genuine, signed sensor
readings through a gateway that can delay, hold back and replay them but cannot forge them. What can the controller
trust? The paper is framed as an **experimental study**; no new mechanism and no novelty claim are made for the
mechanisms (the certified age is TESLA-style, a fixed maximum age is CIP Safety, the margin is control engineering).

## 2. What is built

### Firmware and tests (`system/`)
| Path | What |
|---|---|
| `system/components/core` | portable C: messages, state record, freshness, policy, authority pipeline, sensor node, certified age (`certify.c`), rate monitor (`ratemon.c`), console |
| `system/components/suite`, `bsp` | HMAC/ECDSA over mbedTLS; ESP32 hardware layer |
| `system/firmware/{authority,sensor,selftest}` | the applications and the on-chip module tests |
| `system/tests/host` | host module tests, crash injection, fuzzer, simulator library (Linux/WSL) |
| `system/control` | experiments: `tank.py` (harness), `adversary_search.py`, `adversary_adapt.py`, `sensitivity.py`, `engineering_factor.py`, `minoffset_baseline.py`, `minoffset_theirs.py`, hardware scripts `hw_*.py`, `results/` |
| `system/control/resililoop_ref` | four unmodified files of ResiliLoop (MIT, commit b22cfa7) plus our `shim.c`, used only as a baseline |
| `plc_sim/` | PLC-configuration simulations (tank, reactor). **Not in the paper** (parked, future work) |

Change made in the last session: **persistent learned rate** (`WATCH_PERSIST`, console `monitor persist <sample_ms> [headroom_pct]`).
The monitor's learned fall rate is stored in byte 7 of the state record (units of 16 counts/s, rounded up) and survives an
authority restart; only `monitor reset` or `clear` forgets it. Older firmware refuses a record where byte 7 is set.

### Experiments (all simulation of the compiled firmware on a virtual clock, plus the earlier boards)
- Bench on two ESP32 boards (24,001 trials) and an ESP32-S3 authority check of the monitor: `system/control/RESULTS.md`.
  The reset-line edges on the actuator wire (400/400 with the sensor wire connected, 0/200 without) are **unexplained**.
- Registered searched-adversary campaign: `system/control/PREREG_SEARCH.md`, results `results/confirmatory/`.
  H1-H3 all met (0 of 300 unsafe for four guards when the rate is true; 100 of 100 unsafe for counters alone).
- Sensitivity and engineering-factor tables (exploratory): `results/sensitivity/`, `results/engineering_factor/`.
- Persistent learned rate, registered: `PREREG_ADAPT.md`, `PREREG_ADAPT_ADDENDUM.md`, results `results/adapt/`.
  H4a and H4b **failed** (82 vs 98 unsafe runs of 100; target was half and at most 20). H4c, H4d, H5, H6, H7 held.
  Unsafe pulses 520 -> 369 -> 166 -> 71 (none, adaptive, persistent, persistent +25%); worst shortfall 57 counts.
  The "challenge, certified age" baseline cell (39 of 100) was added after the other cells were seen; it is labelled so.
- Published freshness check as a baseline (not registered): `minoffset_theirs.py`, `results/minoffset_theirs/SUMMARY.md`.
  Their check never notices a constant delay from the start; certified age had 0 unsafe starts in every cell.

### Papers (`paper_v2/rewrite`, local only)
- Sources: `build.py`, `text_*.py`, `rkit.py` (reads `sil/` copies of results), `figs_new.py`, `format_journal.py`, `tune.py`.
- `paper/article 5.5 formatted - updated 2026-12-22.docx` - full paper, 68 pages.
- `paper/article 5.5 cuts highlighted - updated 2026-12-22.docx` - shortened version, 45 pages (built with `CUT=1`).
- `paper_v2/rewrite/CORRECTIONS_FOUND_IN_5.5.md` and `..._cuts.md` - errors found in the hand-edited files.
- **Never overwrite** `paper/article 5.5 formatted.docx`, `paper/article 5.5 cuts highlighted.docx`, or
  `paper_v2/revision_2026-12-07/article_revised.docx` (the user's hand-edited files). Their text is reworded and contains
  errors (see the corrections files); the updated copies were built from the correct text instead.
- `registration_deposit/` - package for an external deposit (registrations, code, raw results, `SHA256SUMS`). **Not uploaded.**

## 3. How to build and run

Windows with WSL Ubuntu (gcc, python3) for firmware logic and campaigns; Python 3.11 on Windows for the papers;
Word is used only to render pages and must be **closed** when you do so.

    # firmware logic tests (builds the simulator library system/build-host/lib/libsim.so)
    wsl -d Ubuntu -- bash system/tests/host/run.sh --fuzz 100000
    # laptop tools
    python -m unittest discover -s system/tests -p "test_*.py"
    # boards (ESP-IDF 5.3.1): system\build.ps1 (ESP32), system\build_s3.ps1 (ESP32-S3); system\run_hardware.ps1 -Auth COMx -Sensor COMy

Campaigns (WSL, from `system/control`, after `run.sh` has built the library). The seed base is part of the registration:

    SEED_BASE=792578055 python3 -B adversary_adapt.py --out results/adapt/h4 --true-fall 125 --scale 3 --confirm 100 --configs "<A0;...;A4>"
    SEED_BASE=792578055 python3 -B adversary_adapt.py --out results/adapt/h7 --true-fall 100 --scale 10 --confirm 300 --configs "<A0;A2;A3;A4>"
    python3 -B minoffset_theirs.py --runs 100 --out results/minoffset_theirs

`runadapt_tmp.sh` and `runadd_tmp.sh` are the throwaway wrappers used for the registered runs; run them with `wsl bash <script>`
from `system/control` (a backgrounded `wsl` call is killed when it returns). Configuration names are in `tank.py` (`CONFIGS`).

Papers (from `paper_v2/rewrite`):

    python build.py                      # CUT=1 python build.py for the shortened version
    PYTHONIOENCODING=utf8 python format_journal.py article_rewrite.docx article_rewrite_journal.docx
    python tune.py article_rewrite_journal.docx article_rewrite_final.docx 11.5 1.42
    powershell -File ..\render_pages.ps1 -File rewrite\article_rewrite_final.docx -Out rewrite\render   # run from paper_v2, Word closed

If new results are added, copy them into `paper_v2/rewrite/sil/` and read them in `rkit.py`; numbers in the text are computed from there.

## 4. Test status

Last run: 2026-12-22, `tests/host/run.sh --fuzz 2000` (not the 100000 of the README), **ALL PC TESTS PASSED**, plain and sanitised:

| module | cases | checks | failed |
|---|---|---|---|
| codec / msg / state / freshness / policy | 8 / 5 / 5 / 4 / 4 | 59 / 39 / 311 / 16 / 20 | 0 |
| suite / authority / sensor / crash | 6 / 17 / 4 / 6 | 111 / 352 / 100 / 2,461 | 0 |
| screen / certify / ratemon | 20 / 5 / 12 | 2,800,696 / 535,395 / 1,375,018 | 0 |
| fuzz | 12 | 47,416 | 0 |

New in this stretch: 1 ratemon case (`persistent_monitor`) and state-record round-trip checks for byte 7.

**Not run:** the Windows tool tests (`system/tests/test_host.py`), `explore.py`, the on-chip selftest, and any board run
since the persistence change. **The persistent monitor has only been tested on the PC.**

## 5. Open problems

Technical
1. Rebuild and flash `firmware/authority` and `selftest` and run on a board before claiming anything about hardware for the persistent
   monitor. Flashing changes what a stored record means: a board with an old record is fine, but old firmware refuses a record with byte 7 set.
2. `tests/host/test_state.c` line 56 gives a compiler warning (missing initialiser for the new field `learned16`); harmless, not fixed.
3. The simulator has no clock drift and a zero check-to-output time, so drift and L were never varied. The plant is an imposed level, not a
   physical process. No physical measurement exists; this caps the paper's claim.
4. A learned rate is only a lower bound on the true fall rate, so it cannot give the guarantee of Proposition 2 (stated in the paper).
   The persistence result is partial: unsafe runs of the counter design fell only from 98 to 82 of 100.
5. The registrations are timestamped by our own hashes only. The `authority.c` hashed in `PREREG_SEARCH.md` (703b29b5...) was an
   uncommitted working copy and **cannot be reproduced**. A deposit made now does not prove the files predate the runs; only a registration
   made before a future campaign does.
6. Strategy space of the searched adversary is nine parameters chosen by us; a second space (adaptive, challenge-observing) was not tried.
7. The ResiliLoop comparison uses their freshness check only, on our decision rule, with our margins and our delay sizes; their plant is slow.
   It is a preprint (v1, 30 Nov 2026) and may change.
8. Two untracked temporary scripts and many result folders are not committed; decide what to commit before anyone else works from this folder.

Paper
9. The hand-edited `5.5` files contain wrong statements, flattened equations (1 of 159 left) and inserted filler; the updated copies replace them.
   Which of the authors' own edits, if any, should be re-applied has not been decided.
10. References not verified: Mohan et al. 2013 (S3A title and venue), McLaughlin et al. 2014 (no DOI), IEC 61508-1:2010, IEC 62443-3-3:2013,
    and the ResiliLoop entry (written from its arXiv page).
11. The Data availability statement, the supplement and the long drafts still describe the old tank experiment and do not cover the new
    code and results; a new Zenodo version is needed.
12. Novelty is limited and was assessed honestly at about 4.3-4.5 out of 10 (self-assessed, limited prior-art search). A venue that values
    measured, registered, negative results is the realistic target. The prior-art search on slow-ramp evasion never ran (API error).
13. Declarations (including ORCIDs: Suresh A's, the Zenodo creators edit, those missing from `authors.py`, the supplement and the long drafts) are
    the owner's to do and were not touched.

## 6. Rules this project follows
- No eFuse is burned; Secure Boot, flash encryption and JTAG disable are out of scope; keep one board in its stock state.
- Flash the sensor first and check its MAC before flashing. Wi-Fi passwords and keys are never stored in the repo or in papers (test keys are git-ignored).
- Papers must not say "real", "physical tank" or "pump" for the bench quantity: it is a hardware-in-the-loop emulation of an unnamed quantity.
- Results are counts of runs, not independent pulses; no pooled-pulse intervals. Simulation and hardware are reported separately.
- Local models only for any ML work. Own devices and own network only; never publish keys or tokens.
