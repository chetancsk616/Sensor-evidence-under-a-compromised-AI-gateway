# Addendum to PREREG_ADAPT.md (written 2026-12-22 after the H4-H7 results were seen)
Not registered in advance: one extra cell, "challenge, certified age" (no monitor), at true fall 125, same code, same SEED_BASE
792578055, scale 3, 100 confirmation runs, so that H4d can be compared inside one campaign. Reported as a post-hoc addition.
Command: `SEED_BASE=792578055 python3 -B adversary_adapt.py --out results/adapt/h4_addendum --true-fall 125 --scale 3 --confirm 100 --configs "challenge, certified age"`
Results of H4-H7 as registered: H4a, H4b failed; H4c, H4d, H5, H6, H7 passed (see results/adapt/h4.log, h7.log).
