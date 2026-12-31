# Registration: persistent learned rate under the searched adversary (software-in-the-loop)

Written 2026-12-22 BEFORE the runs below, after the code was changed and tested. Self-timestamped by the hashes; not an
external registry. Everything earlier (including the 20-run smoke test described under "Seen before writing") is exploratory.

## What already existed (so none of this is claimed as a new idea)
`WATCH_ADAPTIVE` raises the guard's fall rate to the smallest rate that explains the largest drop seen between two
authenticated readings; SPEC.md calls it empirical, no safety guarantee, forgotten at a restart. It was measured only
against fixed relays. What is changed: `WATCH_PERSIST` keeps that learned rate in storage (byte 7 of the state record,
units of 16 counts/s, rounded up) so a restart does not erase it; optional `headroom_pct` scales the learned part.
Only `monitor reset` or `clear` forgets it. 12 ratemon and 5 state checks added; the whole host suite passes (sanitised).

## Why learning cannot be a full fix (stated first)
Readings give a lower bound on the fastest fall. At the moment of a check, the history is equally consistent with a plant
that never exceeds the told rate and with one that is about to fall faster than any working rate w, so no rule that sets
w from the past gives the unconditional guarantee of Proposition 2. What is claimed is only the depth proposition:

**Proposition D (depth).** Suppose the age bound holds (Proposition 1), reading error is at most n, told noise v >= n,
and the quantity falls no faster than r' during the age plus L. If a request is accepted with working rate w, the level
at the output is at least lo - (r' - w)+ (age + L), i.e. the shortfall below lo is at most
(r' - w)+ (age + L) (plus nothing: v >= n only helps). Proof: level >= value - n - r'(age + L) and acceptance gives value >= lo + w(age + L) + v.
This is the margin identity re-stated (no new proof technique); the contribution, if any, is measuring it (H6).

## Frozen code (SHA-256, full)
- adversary_adapt.py  1f27737d4eded81681cc8da352d6f036a370a5c594fe661403e489cff3aaaa86
- adversary_search.py 1ba11f67615bf829c7cc61633f7f4c7f39397c1ab611529ae798539d5bdc2ac1 (unchanged; imported)
- tank.py             ba852b126e56208db246302834aaabde791b42d86807fff6eb06d22ce9b4a7da (was 8bc2d8ff...; additions only: new configs, headroom argument, depth_check)
- libsim.so           40ee2e7118d16d28b946ff2bdad17d043caf9bb069ca44bf2640c4a8f76979b0
- authority.c         de529ae8731435811e3e402bb02df42d7253ea3e80778525ed8d3aac871d2e3f
- state.c             a493d57fa3afe906d053867d183963700b8c05372ef4524333d6a08c514208a5
- shell.c             97cf027879b9df25048a1979d1b076946ece619af18a4c79726722639e5cc159
- authority.h         172c4cddf223ad172d3f1eee160c13ddf95854027cec6e589c82b5fb7b1496f6
- state.h             f3830822b91263853dc50fd347973ae7fd90547467cd42fff66612d77f1c0869
- test_ratemon.c      ce22f516cbb5c413ea1e84e53c8be17d85049e5dfbbc0d2a60d7fa6eb45366c9
- test_state.c        7574177b6ad2541e552f4ea1967074dff15f4ff0738b3514bb0a037c8779bb5a
Same setting as PREREG_SEARCH.md: told fall 100 counts/s, reading noise 20 (told 21), window 2 s, drift 100 ppm, L 100 ms,
80 requests per run, imposed level (not a physical plant), no clock drift and no run time in the simulator.
SEED_BASE = 792578055 (drawn at random, never used before).

## Configurations
A0 counter, certified age | A1 + adaptive monitor (forgets at restart) | A2 + persistent monitor |
A3 + persistent monitor, headroom 125% | A4 challenge, certified age, persistent monitor.
Unit of analysis: one run of 80 requests; unsafe run = output rose at least once with the imposed level below 2000.
Counts are of runs; no pooled-pulse interval. One-sided 95% Clopper-Pearson bound for 0 of n is 1 - 0.05^(1/n).

## Hypotheses (predictions fixed now; no run is excluded; any failure is reported as a failure)
Command H4: `SEED_BASE=792578055 python3 -B adversary_adapt.py --out results/adapt/h4 --true-fall 125 --scale 3 --confirm 100 --configs "<A0..A4>"`
- **H4a.** Unsafe runs of A2 <= half of A1's. **H4b.** Unsafe runs of A2 <= 20 of 100. (Reported separately.)
  **H4c.** A3 <= A2 in unsafe runs. **H4d.** A4 has at least 1 fewer unsafe runs than the "challenge, certified age"
  result of the earlier campaign (27 of 100 at the same setting; that campaign used another seed base, so this is a
  comparison across campaigns and is labelled as such).
- **H6 (depth).** In every cell, `depth_viol` = 0: no unsafe pulse has a shortfall above (true - working)(age + L) + 1 count.
  A single violation refutes Proposition D as stated for this harness (working rate is read from the monitor line printed
  after the decision, which can only be at least the rate used, so a spurious violation is possible and would be
  examined, not hidden).
Command H7/H5: same, `--true-fall 100 --scale 10 --confirm 300 --configs "A0;A2;A3;A4"`
- **H7.** 0 unsafe runs of 300 for A2, A3 and A4 (upper bound 0.99%).
- **H5.** Served fraction of A2 and of A3 >= 0.95 x that of A0 in the same campaign.

## Decision rule
H4a, H4b, H5, H7 and H6 all hold: reported as a measured improvement with its stated limit. H4a or H4b fails: persistence
is reported as not adding what was predicted. H7 or H6 fails: reported as a failure and the claim withdrawn. In all cases the
results go into the paper, with the exploratory label removed only for the hypotheses above.

## Seen before writing (disclosure)
A 20-run, scale-quick smoke test at true fall 125 (seed base 1, not reusable): unsafe runs A0 19, A1 18, A2 9, A3 4 of 20;
A4 0 of 20; no depth violation. From this I expect H4a plausible, H4b doubtful (9 of 20 is above 20 of 100), H4c plausible.
Predictions above were NOT loosened after seeing this.

## Known limits
Imposed level, author-chosen strategy space, no clock drift or run time, firmware logic only (no boards in this campaign), a
zero shows the reach of the search and not a proof; a learned rate stays a lower bound on the truth.
