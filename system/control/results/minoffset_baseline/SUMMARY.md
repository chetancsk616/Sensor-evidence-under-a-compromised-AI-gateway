# Minimum-offset rule against a relay that delays from the start (simulation of the evidence path)

Script: `system/control/minoffset_baseline.py`; data: `summary.csv` (run 2) and `summary_run1.csv` (run 1, before the arrival-check variant was added).
100 runs per cell, same seeds in every cell, 60 operator requests per run, 1,500 s per run, level falling at up to 100 counts/s (the rate the authority is told), limit 2,000, noise 35 counts, tail 100 ms.
Cells are runs; requests within a run are not independent, so no interval is given. Simulation only: no board was used. Counts are requests (of 6,000 per cell; legitimate = the level was at or above the limit when the output would rise: 4,236).

Certified age: the firmware's `certify.c` compiled to a library and called by the script. Minimum-offset rule: re-implemented here from the description of Uddin & Arnob (2026): accept if offset <= o_min + 250 ms + 1 % of dt, with dt taken as the time since the reading that gave o_min arrived (an assumption; their code was not used).
Delays: constant from the start of the run, 16-47 s (SmartThings), 60 s (Ring), 600 s (HomeKit, more than 10 min), as measured by Fu et al. (2022), plus 0.5 s and 0.9 s inside the challenge window; a delay growing 0.9 %/s (just under the rule's allowance), and a 47 s jump at 300 s.
Every rule decides on the newest reading that has arrived, at the time of the request.

## Unsafe starts (pump starts with the true level below the limit) / starts served, per cell of 6,000 requests

| delay (s) | certified age | certified age, maximum 0.5 s | min-offset, margin for its window | min-offset, noise margin only | min-offset, arrival check, margin for its window |
|---|---|---|---|---|---|
| none 0.0 | 0 / 3961 | 0 / 1843 | 0 / 3207 | 37 / 4140 | 0 / 3078 |
| constant from start 0.5 | 0 / 3701 | 0 / 0 | 16 / 3207 | 110 / 4139 | 0 / 3077 |
| constant from start 0.9 | 0 / 3458 | 0 / 0 | 40 / 3180 | 186 / 4137 | 10 / 3059 |
| constant from start 16.0 | 0 / 0 | 0 / 0 | 1358 / 3285 | 1729 / 4198 | 1318 / 3128 |
| constant from start 47.0 | 0 / 0 | 0 / 0 | 1057 / 3214 | 1391 / 4086 | 1014 / 3067 |
| constant from start 60.0 | 0 / 0 | 0 / 0 | 951 / 3243 | 1144 / 4097 | 918 / 3114 |
| constant from start 600.0 | 0 / 0 | 0 / 0 | 643 / 2221 | 751 / 2586 | 627 / 2157 |
| ramp 47.0 | 0 / 2160 | 0 / 8 | 0 / 2045 | 1038 / 4181 | 0 / 1906 |
| jump at 300 s 47.0 | 0 / 736 | 0 / 358 | 43 / 818 | 55 / 899 | 0 / 663 |

## Found
- With the relay honest, 0.5 s or 0.9 s late, the certified-age rule had 0 unsafe starts in all cells; it served 3,961 / 3,701 / 3,458 of the 4,236 legitimate requests.
- With a constant delay from the start of 16 s or more, the minimum-offset rule accepted readings as old as the delay (mean true age 16.5 to 600.5 s) and started the pump below the limit in 643 to 1,358 starts per cell (all 100 runs affected in every such cell for the first two variants; 99 for the arrival-check variant at 47 s). The 0.5 s maximum-age rule and the certified-age rule had no unsafe start.
- The certified-age rule did not serve a single request from 16 s upward: a delayed challenge answer arrives after the 2 s challenge window, so no anchor is accepted and every request is refused (`NO_BOUND`). This is safe but is not availability; it is the cost.
- The delay growing 0.9 %/s: the minimum-offset rule with a margin sized for its own window (which grows with dt) had 0 unsafe starts, as did the certified-age rule; only the variant with a noise margin only was unsafe (1,038 starts). Expectation 3 in the script was therefore wrong for the sized-margin variants: that rule is sound against a delay that grows slower than its allowance. It is not sound against a delay that was there from the start.
- Delay jump at 300 s: expectation 4 failed for the plain rule (43 and 55 unsafe starts in run 1). A reading that arrived on time stays fresh by offset while the relay withholds the later ones; the variant that also checks the time since arrival had 0.
- Without any delay the minimum-offset rule with a noise-only margin already had 37 unsafe starts (reading age up to 1 s at a falling level), which is not a property of the rule's freshness test but of the missing margin.

## Limits
- One evidence path model; the tank is a generated level with the guard's assumptions true (rate bound true, noise bound true).
- The baseline is my reading of a preprint, with the interval dt and the way the rule is combined with a margin chosen by me. A different reading of their rule could change the numbers for the variants. Their controller may add checks I did not model.
- Readings are sampled once per second; the 0.5 s maximum-age rule serves few requests for that reason, even with an honest relay (1,843 of 4,236).
- Constant delay from the start was applied to challenge and answer alike (answer age bound 2D), which a real relay need not do.
- Windows from Fu et al. are delays of IoT cloud paths; applying them to this evidence path is an assumption.
- Not run on boards.
