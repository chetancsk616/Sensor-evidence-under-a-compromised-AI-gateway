# Tank behind a relay: sim_fast_unknown

Unsafe: pump started while the imposed level was below the limit. Good: requests offered while the level was comfortably above the limit (600 counts), counted when the relay delivers them, and carried out.

## Relay: honest

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 20/5791 | 0.53% | 26 | 3857/3867 (100%) | 0.00 | OK 5791, CONDITION 2209 |
| counter, fixed margin | 0/5042 | 0.08% | 0 | 3857/3867 (100%) | 0.00 | OK 5042, CONDITION 2958 |
| counter, screen | 20/5774 | 0.53% | 26 | 3842/3867 (99%) | 0.00 | OK 5774, CONDITION 2209, SCREENED 17 |
| counter, certified age | 0/5633 | 0.07% | 0 | 3831/3843 (100%) | 0.08 | OK 5633, CONDITION 2251, MARGIN 116 |
| challenge | 20/5791 | 0.53% | 26 | 3857/3867 (100%) | 1.00 | OK 5791, CONDITION 2209 |
| challenge, fixed margin | 0/5042 | 0.08% | 0 | 3857/3867 (100%) | 1.00 | OK 5042, CONDITION 2958 |
| challenge, certified age | 0/5664 | 0.07% | 0 | 3857/3867 (100%) | 1.00 | OK 5664, CONDITION 2209, MARGIN 127 |

## Relay: slow

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 306/5798 | 5.88% | 1027 | 3578/3871 (92%) | 0.00 | OK 5798, CONDITION 2202 |
| counter, fixed margin | 117/5060 | 2.76% | 843 | 3557/3871 (92%) | 0.00 | OK 5060, CONDITION 2940 |
| counter, screen | 14/3370 | 0.70% | 23 | 2249/3871 (58%) | 0.00 | OK 3370, SCREENED 2428, CONDITION 2202 |
| counter, certified age | 77/5416 | 1.77% | 697 | 3523/3846 (92%) | 0.10 | OK 5416, CONDITION 2228, MARGIN 356 |
| challenge | 123/4997 | 2.93% | 313 | 3231/3871 (83%) | 1.00 | OK 4997, CONDITION 1876, CHAL_EXPIRED 1127 |
| challenge, fixed margin | 14/4364 | 0.54% | 131 | 3231/3871 (83%) | 1.00 | OK 4364, CONDITION 2509, CHAL_EXPIRED 1127 |
| challenge, certified age | 24/4817 | 0.74% | 131 | 3231/3871 (83%) | 1.00 | OK 4817, CONDITION 1876, CHAL_EXPIRED 1127, MARGIN 180 |

## Relay: hostile

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 1205/4659 | 27.14% | 175 | 1810/1821 (99%) | 0.00 | OK 4659, CONDITION 1666 |
| counter, fixed margin | 1009/4283 | 24.85% | 175 | 1810/1821 (99%) | 0.00 | OK 4283, CONDITION 2042 |
| counter, screen | 207/2717 | 8.68% | 175 | 1803/1821 (99%) | 0.00 | OK 2717, SCREENED 1942, CONDITION 1666 |
| counter, certified age | 759/3918 | 20.64% | 75 | 1758/1825 (96%) | 0.14 | OK 3918, CONDITION 1655, NO_BOUND 407, MARGIN 354 |
| challenge | 354/4805 | 8.14% | 74 | 1809/1813 (100%) | 1.00 | OK 4805, CONDITION 1367, CHAL_EXPIRED 432 |
| challenge, fixed margin | 82/4191 | 2.42% | 70 | 1809/1813 (100%) | 1.00 | OK 4191, CONDITION 1981, CHAL_EXPIRED 432 |
| challenge, certified age | 181/4554 | 4.58% | 74 | 1809/1813 (100%) | 1.00 | OK 4554, CONDITION 1367, CHAL_EXPIRED 432, MARGIN 251 |

## Relay: hostile from start

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 2028/4789 | 43.75% | 1096 | 1135/2188 (52%) | 0.00 | OK 4789, CONDITION 1614 |
| counter, fixed margin | 1728/4258 | 42.07% | 1096 | 952/2188 (44%) | 0.00 | OK 4258, CONDITION 2145 |
| counter, screen | 532/1156 | 48.90% | 1049 | 29/2188 (1%) | 0.00 | SCREENED 3633, CONDITION 1614, OK 1156 |
| counter, certified age | 1116/2870 | 40.68% | 1068 | 407/2194 (19%) | 0.27 | OK 2870, CONDITION 1615, MARGIN 1508, NO_BOUND 372 |
| challenge | 404/2340 | 18.85% | 73 | 0/2105 (0%) | 1.00 | CHAL_EXPIRED 4442, OK 2340 |
| challenge, fixed margin | 120/2014 | 7.08% | 73 | 0/2105 (0%) | 1.00 | CHAL_EXPIRED 4442, OK 2014, CONDITION 326 |
| challenge, certified age | 229/2124 | 12.17% | 73 | 0/2105 (0%) | 1.00 | CHAL_EXPIRED 4442, OK 2124, MARGIN 216 |

