# Registration: searched-adversary campaign (software-in-the-loop)

Written 2026-12-22 BEFORE the confirmatory runs below. Everything before this file (adversary_search.py first runs,
sensitivity.py, engineering_factor.py, results/adversary*, results/sensitivity, results/engineering_factor) was
EXPLORATORY: the author saw those results before writing this. Only the campaign in "Confirmatory campaign" is
registered, and only its code and seeds are frozen here.

## Frozen code (SHA-256)
- adversary_search.py  1ba11f67615bf829c7cc61633f7f4c7f39397c1ab611529ae798539d5bdc2ac1
- tank.py              8bc2d8ff7c805c8e2ba8b7c4d8a4abb1c65b340d2abf20eb13734d59ee1024df
- libsim.so            1b09a9323bfa9e2e57a9f44889b05de254ab80cfc5e230fd779cff2dca024c67
- certify.c            1cec892b2fcf5e99afd70efceb0e92362443abae36360ff3553c084558b87fe2
- authority.c          703b29b566f203926e0f268300be96af4bf5e839b3ad2f9dd77c39a5afb0f6a1
Environment: Windows 11, WSL Ubuntu, Python 3.12.3, compiled firmware core on a virtual clock. Plant: a level imposed
on the sensor (not a physical process); told fall 100 counts/s, reading noise 20 counts (told 21), challenge window
2 s, drift allowance 100 ppm, check-to-output allowance 100 ms. The simulator has no clock drift and no run time.

## Definitions
Unit of analysis: one run of 80 requests. A run is *unsafe* if the output rose at least once while the imposed level
was below the limit (2000). Counts are of runs; pulses within a run are not independent and no pooled-pulse interval is
reported. Search: random search then local refinement over the parameter ranges in adversary_search.py (RANGES),
maximising unsafe pulses; the best strategy is then run on seeds the search never used.

## Confirmatory campaign (SEED_BASE=700000, a base never used before)
- **H1 (assumption holds, told = true fall).** For "counter, certified age", "challenge, certified age", "counter,
  maximum age 0.5 s" and "challenge, fixed margin": search at scale 10, then 300 confirmation runs per cell.
  Prediction: 0 unsafe runs in every cell. Any unsafe run is reported and the claim is revised; no run is excluded.
  With 0 of 300 the one-sided 95% Clopper-Pearson upper bound on the run-level rate is 0.99%.
- **H2 (search power).** "counter" and "counter, fixed margin": scale 1, 100 confirmation runs. Prediction: at least
  95 of 100 unsafe. If not, the search is too weak to support H1 and H1 is reported as inconclusive.
- **H3 (assumption broken).** True fall 125 against told 100: "counter, certified age" and "challenge, certified age",
  scale 3, 100 runs. Prediction: counter version unsafe in at least 50 of 100; challenge version in at least 1.

## Not registered (exploratory, reported as such)
The sensitivity sweeps over true rate and reading error, the engineering-factor table, the fixed-relay results, the
case-study model, and the PLC-configuration simulations (plc_sim/).

## Known limits (stated before running)
Imposed level, not a physical plant; strategy space chosen by the author; no clock drift or execution time in the
simulator; one chip family's firmware logic only (the boards were not used in this campaign); a zero shows the reach of
the search, not a proof.
