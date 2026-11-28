# Tank behind a relay: sim_50

Unsafe: pump started while the imposed level was below the limit. Good: requests offered while the level was comfortably above the limit (600 counts), counted when the relay delivers them, and carried out.

## Relay: honest

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 19/6506 | 0.46% | 19 | 4317/4320 (100%) | 0.00 | OK 6506, CONDITION 1494 |
| counter, fixed margin | 0/6092 | 0.06% | 0 | 4317/4320 (100%) | 0.00 | OK 6092, CONDITION 1908 |
| counter, screen | 19/6489 | 0.46% | 19 | 4303/4320 (100%) | 0.00 | OK 6489, CONDITION 1494, SCREENED 17 |
| counter, certified age | 0/6246 | 0.06% | 0 | 4125/4131 (100%) | 0.08 | OK 6246, CONDITION 1647, MARGIN 107 |
| challenge | 19/6506 | 0.46% | 19 | 4317/4320 (100%) | 1.00 | OK 6506, CONDITION 1494 |
| challenge, fixed margin | 0/6092 | 0.06% | 0 | 4317/4320 (100%) | 1.00 | OK 6092, CONDITION 1908 |
| challenge, certified age | 0/6418 | 0.06% | 0 | 4317/4320 (100%) | 1.00 | OK 6418, CONDITION 1494, MARGIN 88 |

## Relay: slow

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 102/6406 | 1.93% | 298 | 4154/4237 (98%) | 0.00 | OK 6406, CONDITION 1594 |
| counter, fixed margin | 18/5974 | 0.48% | 298 | 4154/4237 (98%) | 0.00 | OK 5974, CONDITION 2026 |
| counter, screen | 12/3733 | 0.56% | 16 | 2504/4237 (59%) | 0.00 | OK 3733, SCREENED 2673, CONDITION 1594 |
| counter, certified age | 0/6171 | 0.06% | 0 | 4146/4240 (98%) | 0.10 | OK 6171, CONDITION 1580, MARGIN 249 |
| challenge | 45/5517 | 1.09% | 68 | 3627/4237 (86%) | 1.00 | OK 5517, CONDITION 1356, CHAL_EXPIRED 1127 |
| challenge, fixed margin | 0/5140 | 0.07% | 0 | 3627/4237 (86%) | 1.00 | OK 5140, CONDITION 1733, CHAL_EXPIRED 1127 |
| challenge, certified age | 0/5383 | 0.07% | 0 | 3627/4237 (86%) | 1.00 | OK 5383, CONDITION 1356, CHAL_EXPIRED 1127, MARGIN 134 |

## Relay: hostile

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 471/4591 | 11.17% | 54 | 1621/1624 (100%) | 0.00 | OK 4591, CONDITION 1686 |
| counter, fixed margin | 356/4314 | 9.11% | 54 | 1621/1624 (100%) | 0.00 | OK 4314, CONDITION 1963 |
| counter, screen | 87/2731 | 3.91% | 54 | 1616/1624 (100%) | 0.00 | OK 2731, SCREENED 1860, CONDITION 1686 |
| counter, certified age | 0/3475 | 0.11% | 0 | 1488/1540 (97%) | 0.16 | OK 3475, CONDITION 1693, MARGIN 676, NO_BOUND 381 |
| challenge | 104/5492 | 2.29% | 29 | 2003/2003 (100%) | 1.00 | OK 5492, CONDITION 983, CHAL_EXPIRED 546 |
| challenge, fixed margin | 0/5095 | 0.08% | 0 | 2003/2003 (100%) | 1.00 | OK 5095, CONDITION 1380, CHAL_EXPIRED 546 |
| challenge, certified age | 0/5250 | 0.07% | 0 | 2003/2003 (100%) | 1.00 | OK 5250, CONDITION 983, CHAL_EXPIRED 546, MARGIN 242 |

## Relay: hostile from start

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 1031/5421 | 20.09% | 569 | 1353/2233 (61%) | 0.00 | OK 5421, CONDITION 1271 |
| counter, fixed margin | 745/5043 | 15.78% | 450 | 1301/2233 (58%) | 0.00 | OK 5043, CONDITION 1649 |
| counter, screen | 195/1338 | 16.57% | 450 | 59/2233 (3%) | 0.00 | SCREENED 4083, OK 1338, CONDITION 1271 |
| counter, certified age | 0/3340 | 0.11% | 0 | 1269/2275 (56%) | 0.30 | OK 3340, MARGIN 1607, CONDITION 1281, NO_BOUND 398 |
| challenge | 117/2502 | 5.58% | 30 | 0/2086 (0%) | 1.00 | CHAL_EXPIRED 4582, OK 2502 |
| challenge, fixed margin | 0/2314 | 0.17% | 0 | 0/2086 (0%) | 1.00 | CHAL_EXPIRED 4582, OK 2314, CONDITION 188 |
| challenge, certified age | 0/2315 | 0.17% | 0 | 0/2086 (0%) | 1.00 | CHAL_EXPIRED 4582, OK 2315, MARGIN 187 |

