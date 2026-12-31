# Tank behind a relay: age_sim_fast_unknown

Unsafe: pump started while the imposed level was below the limit. Good: requests offered while the level was comfortably above the limit (600 counts), counted when the relay delivers them, and carried out.

## Relay: honest

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 0/5633 | 0.07% | 0 | 3831/3843 (100%) | 0.08 | OK 5633, CONDITION 2251, MARGIN 116 |
| counter, maximum age 0.5 s | 0/5500 | 0.07% | 0 | 3831/3843 (100%) | 0.08 | OK 5500, CONDITION 2251, MARGIN 249 |
| counter, maximum age 2 s | 0/5008 | 0.08% | 0 | 3831/3843 (100%) | 0.08 | OK 5008, CONDITION 2251, MARGIN 741 |
| counter, maximum age 5 s | 0/4059 | 0.09% | 0 | 3831/3843 (100%) | 0.08 | OK 4059, CONDITION 2251, MARGIN 1690 |
| counter, maximum age 10 s | 0/2436 | 0.16% | 0 | 2436/3843 (63%) | 0.08 | MARGIN 3313, OK 2436, CONDITION 2251 |

## Relay: slow

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 77/5416 | 1.77% | 697 | 3523/3846 (92%) | 0.10 | OK 5416, CONDITION 2228, MARGIN 356 |
| counter, maximum age 0.5 s | 0/3492 | 0.11% | 0 | 2451/3846 (64%) | 0.10 | OK 3492, CONDITION 2228, TOO_OLD 2126, MARGIN 154 |
| counter, maximum age 2 s | 10/4388 | 0.42% | 70 | 3201/3846 (83%) | 0.10 | OK 4388, CONDITION 2228, TOO_OLD 778, MARGIN 606 |
| counter, maximum age 5 s | 11/4010 | 0.49% | 248 | 3498/3846 (91%) | 0.10 | OK 4010, CONDITION 2228, MARGIN 1663, TOO_OLD 99 |
| counter, maximum age 10 s | 5/2443 | 0.48% | 697 | 2386/3846 (62%) | 0.10 | MARGIN 3324, OK 2443, CONDITION 2228, TOO_OLD 5 |

## Relay: hostile

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 759/3918 | 20.64% | 75 | 1758/1825 (96%) | 0.14 | OK 3918, CONDITION 1655, NO_BOUND 407, MARGIN 354 |
| counter, maximum age 0.5 s | 0/2209 | 0.17% | 0 | 1758/1825 (96%) | 0.14 | OK 2209, TOO_OLD 1963, CONDITION 1655, NO_BOUND 407 |
| counter, maximum age 2 s | 33/2561 | 1.80% | 75 | 1758/1825 (96%) | 0.14 | OK 2561, CONDITION 1655, TOO_OLD 1368, NO_BOUND 407 |
| counter, maximum age 5 s | 100/2688 | 4.50% | 74 | 1758/1825 (96%) | 0.14 | OK 2688, CONDITION 1655, MARGIN 816, TOO_OLD 768 |
| counter, maximum age 10 s | 249/2089 | 13.38% | 73 | 1286/1825 (70%) | 0.14 | OK 2089, MARGIN 1798, CONDITION 1655, NO_BOUND 407 |

## Relay: hostile from start

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter, certified age | 1116/2870 | 40.68% | 1068 | 407/2194 (19%) | 0.27 | OK 2870, CONDITION 1615, MARGIN 1508, NO_BOUND 372 |
| counter, maximum age 0.5 s | 0/0 | – | 0 | 0/2194 (0%) | 0.27 | TOO_OLD 4340, CONDITION 1615, NO_BOUND 372, MARGIN 38 |
| counter, maximum age 2 s | 41/490 | 11.15% | 68 | 0/2194 (0%) | 0.27 | TOO_OLD 3687, CONDITION 1615, OK 490, NO_BOUND 372 |
| counter, maximum age 5 s | 118/1093 | 12.77% | 257 | 145/2194 (7%) | 0.27 | TOO_OLD 2688, CONDITION 1615, OK 1093, MARGIN 597 |
| counter, maximum age 10 s | 289/1284 | 24.87% | 666 | 268/2194 (12%) | 0.27 | CONDITION 1615, MARGIN 1587, TOO_OLD 1507, OK 1284 |

## All relays together

| Configuration | Unsafe pulses | Upper 95% limit | Challenges per request |
|---|---|---|---|
| counter, certified age | 1952/17837 | 11.41% | 0.15 |
| counter, maximum age 0.5 s | 0/11201 | 0.03% | 0.15 |
| counter, maximum age 2 s | 84/12447 | 0.83% | 0.15 |
| counter, maximum age 5 s | 229/11850 | 2.20% | 0.15 |
| counter, maximum age 10 s | 543/8252 | 7.14% | 0.15 |

