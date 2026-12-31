# Tank behind a relay: age_sim_200

Unsafe: pump started while the imposed level was below the limit. Good: requests offered while the level was comfortably above the limit (600 counts), counted when the relay delivers them, and carried out.

## Relay: honest

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 0/5606 | 0.07% | 0 | 3831/3843 (100%) | 0.08 | OK 5606, CONDITION 2251, MARGIN 143 |
| counter, maximum age 0.5 s | 0/5302 | 0.07% | 0 | 3831/3843 (100%) | 0.08 | OK 5302, CONDITION 2251, MARGIN 447 |
| counter, maximum age 2 s | 0/4321 | 0.09% | 0 | 3831/3843 (100%) | 0.08 | OK 4321, CONDITION 2251, MARGIN 1428 |
| counter, maximum age 5 s | 0/2399 | 0.16% | 0 | 2399/3843 (62%) | 0.08 | MARGIN 3350, OK 2399, CONDITION 2251 |
| counter, maximum age 10 s | 0/0 | – | 0 | 0/3843 (0%) | 0.08 | MARGIN 5749, CONDITION 2251 |

## Relay: slow

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 0/5141 | 0.07% | 0 | 3514/3846 (91%) | 0.10 | OK 5141, CONDITION 2228, MARGIN 631 |
| counter, maximum age 0.5 s | 0/3378 | 0.11% | 0 | 2451/3846 (64%) | 0.10 | OK 3378, CONDITION 2228, TOO_OLD 2126, MARGIN 268 |
| counter, maximum age 2 s | 0/3794 | 0.10% | 0 | 3201/3846 (83%) | 0.10 | OK 3794, CONDITION 2228, MARGIN 1200, TOO_OLD 778 |
| counter, maximum age 5 s | 0/2364 | 0.16% | 0 | 2333/3846 (61%) | 0.10 | MARGIN 3309, OK 2364, CONDITION 2228, TOO_OLD 99 |
| counter, maximum age 10 s | 0/0 | – | 0 | 0/3846 (0%) | 0.10 | MARGIN 5767, CONDITION 2228, TOO_OLD 5 |

## Relay: hostile

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 0/2962 | 0.13% | 0 | 1758/1825 (96%) | 0.14 | OK 2962, CONDITION 1655, MARGIN 1310, NO_BOUND 407 |
| counter, maximum age 0.5 s | 0/2155 | 0.18% | 0 | 1758/1825 (96%) | 0.14 | OK 2155, TOO_OLD 1963, CONDITION 1655, NO_BOUND 407 |
| counter, maximum age 2 s | 0/2330 | 0.16% | 0 | 1758/1825 (96%) | 0.14 | OK 2330, CONDITION 1655, TOO_OLD 1368, MARGIN 574 |
| counter, maximum age 5 s | 0/1828 | 0.21% | 0 | 1278/1825 (70%) | 0.14 | OK 1828, MARGIN 1676, CONDITION 1655, TOO_OLD 768 |
| counter, maximum age 10 s | 0/0 | – | 0 | 0/1825 (0%) | 0.14 | MARGIN 3887, CONDITION 1655, NO_BOUND 407, TOO_OLD 385 |

## Relay: hostile from start

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 0/1037 | 0.37% | 0 | 213/2194 (10%) | 0.27 | MARGIN 3341, CONDITION 1615, OK 1037, NO_BOUND 372 |
| counter, maximum age 0.5 s | 0/0 | – | 0 | 0/2194 (0%) | 0.27 | TOO_OLD 4340, CONDITION 1615, NO_BOUND 372, MARGIN 38 |
| counter, maximum age 2 s | 0/413 | 0.92% | 0 | 0/2194 (0%) | 0.27 | TOO_OLD 3687, CONDITION 1615, OK 413, NO_BOUND 372 |
| counter, maximum age 5 s | 0/660 | 0.58% | 0 | 136/2194 (6%) | 0.27 | TOO_OLD 2688, CONDITION 1615, MARGIN 1030, OK 660 |
| counter, maximum age 10 s | 0/0 | – | 0 | 0/2194 (0%) | 0.27 | MARGIN 2871, CONDITION 1615, TOO_OLD 1507, NO_BOUND 372 |

## All relays together

| Configuration | Unsafe pulses | Upper 95% limit | Challenges per request |
|---|---|---|---|
| counter, certified age | 0/14746 | 0.03% | 0.15 |
| counter, maximum age 0.5 s | 0/10835 | 0.04% | 0.15 |
| counter, maximum age 2 s | 0/10858 | 0.04% | 0.15 |
| counter, maximum age 5 s | 0/7251 | 0.05% | 0.15 |
| counter, maximum age 10 s | 0/0 | – | 0.15 |

