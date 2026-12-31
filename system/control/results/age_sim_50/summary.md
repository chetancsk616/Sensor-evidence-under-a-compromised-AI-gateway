# Tank behind a relay: age_sim_50

Unsafe: pump started while the imposed level was below the limit. Good: requests offered while the level was comfortably above the limit (600 counts), counted when the relay delivers them, and carried out.

## Relay: honest

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 0/6246 | 0.06% | 0 | 4125/4131 (100%) | 0.08 | OK 6246, CONDITION 1647, MARGIN 107 |
| counter, maximum age 0.5 s | 0/6161 | 0.06% | 0 | 4125/4131 (100%) | 0.08 | OK 6161, CONDITION 1647, MARGIN 192 |
| counter, maximum age 2 s | 0/5901 | 0.07% | 0 | 4125/4131 (100%) | 0.08 | OK 5901, CONDITION 1647, MARGIN 452 |
| counter, maximum age 5 s | 0/5338 | 0.07% | 0 | 4125/4131 (100%) | 0.08 | OK 5338, CONDITION 1647, MARGIN 1015 |
| counter, maximum age 10 s | 0/4408 | 0.09% | 0 | 4125/4131 (100%) | 0.08 | OK 4408, MARGIN 1945, CONDITION 1647 |

## Relay: slow

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 0/6171 | 0.06% | 0 | 4146/4240 (98%) | 0.10 | OK 6171, CONDITION 1580, MARGIN 249 |
| counter, maximum age 0.5 s | 0/3944 | 0.10% | 0 | 2677/4240 (63%) | 0.10 | OK 3944, TOO_OLD 2360, CONDITION 1580, MARGIN 116 |
| counter, maximum age 2 s | 0/5165 | 0.07% | 0 | 3633/4240 (86%) | 0.10 | OK 5165, CONDITION 1580, TOO_OLD 864, MARGIN 391 |
| counter, maximum age 5 s | 0/5347 | 0.07% | 0 | 4086/4240 (96%) | 0.10 | OK 5347, CONDITION 1580, MARGIN 963, TOO_OLD 110 |
| counter, maximum age 10 s | 0/4537 | 0.08% | 0 | 4144/4240 (98%) | 0.10 | OK 4537, MARGIN 1878, CONDITION 1580, TOO_OLD 5 |

## Relay: hostile

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 0/3475 | 0.11% | 0 | 1488/1540 (97%) | 0.16 | OK 3475, CONDITION 1693, MARGIN 676, NO_BOUND 381 |
| counter, maximum age 0.5 s | 0/2152 | 0.18% | 0 | 1488/1540 (97%) | 0.16 | OK 2152, TOO_OLD 1945, CONDITION 1693, NO_BOUND 381 |
| counter, maximum age 2 s | 0/2516 | 0.15% | 0 | 1488/1540 (97%) | 0.16 | OK 2516, CONDITION 1693, TOO_OLD 1421, NO_BOUND 381 |
| counter, maximum age 5 s | 0/2700 | 0.14% | 0 | 1488/1540 (97%) | 0.16 | OK 2700, CONDITION 1693, TOO_OLD 896, MARGIN 555 |
| counter, maximum age 10 s | 0/2263 | 0.17% | 0 | 1488/1540 (97%) | 0.16 | OK 2263, CONDITION 1693, MARGIN 1082, TOO_OLD 806 |

## Relay: hostile from start

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 0/3340 | 0.11% | 0 | 1269/2275 (56%) | 0.30 | OK 3340, MARGIN 1607, CONDITION 1281, NO_BOUND 398 |
| counter, maximum age 0.5 s | 0/0 | – | 0 | 0/2275 (0%) | 0.30 | TOO_OLD 4936, CONDITION 1281, NO_BOUND 398, MARGIN 11 |
| counter, maximum age 2 s | 0/529 | 0.72% | 0 | 0/2275 (0%) | 0.30 | TOO_OLD 4313, CONDITION 1281, OK 529, NO_BOUND 398 |
| counter, maximum age 5 s | 0/1230 | 0.31% | 0 | 190/2275 (8%) | 0.30 | TOO_OLD 3413, CONDITION 1281, OK 1230, NO_BOUND 398 |
| counter, maximum age 10 s | 0/1711 | 0.22% | 0 | 710/2275 (31%) | 0.30 | TOO_OLD 2358, OK 1711, CONDITION 1281, MARGIN 878 |

## All relays together

| Configuration | Unsafe pulses | Upper 95% limit | Challenges per request |
|---|---|---|---|
| counter, certified age | 0/19232 | 0.02% | 0.16 |
| counter, maximum age 0.5 s | 0/12257 | 0.03% | 0.16 |
| counter, maximum age 2 s | 0/14111 | 0.03% | 0.16 |
| counter, maximum age 5 s | 0/14615 | 0.03% | 0.16 |
| counter, maximum age 10 s | 0/12919 | 0.03% | 0.16 |

