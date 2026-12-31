# Tank behind a relay: age_sim

Unsafe: pump started while the imposed level was below the limit. Good: requests offered while the level was comfortably above the limit (600 counts), counted when the relay delivers them, and carried out.

## Relay: honest

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 0/5980 | 0.06% | 0 | 4021/4024 (100%) | 0.08 | OK 5980, CONDITION 1900, MARGIN 120 |
| counter, maximum age 0.5 s | 0/5845 | 0.07% | 0 | 4021/4024 (100%) | 0.08 | OK 5845, CONDITION 1900, MARGIN 255 |
| counter, maximum age 2 s | 0/5329 | 0.07% | 0 | 4021/4024 (100%) | 0.08 | OK 5329, CONDITION 1900, MARGIN 771 |
| counter, maximum age 5 s | 0/4267 | 0.09% | 0 | 4021/4024 (100%) | 0.08 | OK 4267, CONDITION 1900, MARGIN 1833 |
| counter, maximum age 10 s | 0/2498 | 0.15% | 0 | 2498/4024 (62%) | 0.08 | MARGIN 3602, OK 2498, CONDITION 1900 |

## Relay: slow

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 0/5756 | 0.07% | 0 | 3750/3942 (95%) | 0.10 | OK 5756, CONDITION 1876, MARGIN 368 |
| counter, maximum age 0.5 s | 0/3768 | 0.10% | 0 | 2506/3942 (64%) | 0.10 | OK 3768, TOO_OLD 2193, CONDITION 1876, MARGIN 163 |
| counter, maximum age 2 s | 0/4621 | 0.08% | 0 | 3344/3942 (85%) | 0.10 | OK 4621, CONDITION 1876, TOO_OLD 801, MARGIN 702 |
| counter, maximum age 5 s | 0/4125 | 0.09% | 0 | 3715/3942 (94%) | 0.10 | OK 4125, MARGIN 1897, CONDITION 1876, TOO_OLD 102 |
| counter, maximum age 10 s | 0/2384 | 0.16% | 0 | 2377/3942 (60%) | 0.10 | MARGIN 3737, OK 2384, CONDITION 1876, TOO_OLD 3 |

## Relay: hostile

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 0/3238 | 0.12% | 0 | 1667/1722 (97%) | 0.16 | OK 3238, CONDITION 1736, MARGIN 912, NO_BOUND 374 |
| counter, maximum age 0.5 s | 0/2121 | 0.18% | 0 | 1667/1722 (97%) | 0.16 | OK 2121, TOO_OLD 1955, CONDITION 1736, NO_BOUND 374 |
| counter, maximum age 2 s | 0/2422 | 0.16% | 0 | 1667/1722 (97%) | 0.16 | OK 2422, CONDITION 1736, TOO_OLD 1426, NO_BOUND 374 |
| counter, maximum age 5 s | 0/2505 | 0.15% | 0 | 1667/1722 (97%) | 0.16 | OK 2505, CONDITION 1736, TOO_OLD 874, MARGIN 771 |
| counter, maximum age 10 s | 0/1821 | 0.21% | 0 | 1253/1722 (73%) | 0.16 | OK 1821, CONDITION 1736, MARGIN 1590, TOO_OLD 739 |

## Relay: hostile from start

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 0/2155 | 0.18% | 0 | 689/2298 (30%) | 0.29 | MARGIN 2446, OK 2155, CONDITION 1474, NO_BOUND 388 |
| counter, maximum age 0.5 s | 0/0 | – | 0 | 0/2298 (0%) | 0.29 | TOO_OLD 4583, CONDITION 1474, NO_BOUND 388, MARGIN 18 |
| counter, maximum age 2 s | 0/471 | 0.81% | 0 | 0/2298 (0%) | 0.29 | TOO_OLD 3961, CONDITION 1474, OK 471, NO_BOUND 388 |
| counter, maximum age 5 s | 0/1026 | 0.37% | 0 | 177/2298 (8%) | 0.29 | TOO_OLD 3038, CONDITION 1474, OK 1026, MARGIN 537 |
| counter, maximum age 10 s | 0/1007 | 0.38% | 0 | 450/2298 (20%) | 0.29 | TOO_OLD 2030, MARGIN 1564, CONDITION 1474, OK 1007 |

## All relays together

| Configuration | Unsafe pulses | Upper 95% limit | Challenges per request |
|---|---|---|---|
| counter, certified age | 0/17129 | 0.02% | 0.16 |
| counter, maximum age 0.5 s | 0/11734 | 0.03% | 0.16 |
| counter, maximum age 2 s | 0/12843 | 0.03% | 0.16 |
| counter, maximum age 5 s | 0/11923 | 0.03% | 0.16 |
| counter, maximum age 10 s | 0/7710 | 0.05% | 0.16 |

