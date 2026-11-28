# Tank behind a relay: sim_200

Unsafe: pump started while the imposed level was below the limit. Good: requests offered while the level was comfortably above the limit (600 counts), counted when the relay delivers them, and carried out.

## Relay: honest

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 20/5791 | 0.53% | 26 | 3857/3867 (100%) | 0.00 | OK 5791, CONDITION 2209 |
| counter, fixed margin | 0/4361 | 0.09% | 0 | 3857/3867 (100%) | 0.00 | OK 4361, CONDITION 3639 |
| counter, screen | 20/5774 | 0.53% | 26 | 3842/3867 (99%) | 0.00 | OK 5774, CONDITION 2209, SCREENED 17 |
| counter, certified age | 0/5606 | 0.07% | 0 | 3831/3843 (100%) | 0.08 | OK 5606, CONDITION 2251, MARGIN 143 |
| challenge | 20/5791 | 0.53% | 26 | 3857/3867 (100%) | 1.00 | OK 5791, CONDITION 2209 |
| challenge, fixed margin | 0/4361 | 0.09% | 0 | 3857/3867 (100%) | 1.00 | OK 4361, CONDITION 3639 |
| challenge, certified age | 0/5603 | 0.07% | 0 | 3857/3867 (100%) | 1.00 | OK 5603, CONDITION 2209, MARGIN 188 |

## Relay: slow

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 306/5798 | 5.88% | 1027 | 3578/3871 (92%) | 0.00 | OK 5798, CONDITION 2202 |
| counter, fixed margin | 42/4387 | 1.29% | 621 | 3551/3871 (92%) | 0.00 | OK 4387, CONDITION 3613 |
| counter, screen | 14/3370 | 0.70% | 23 | 2249/3871 (58%) | 0.00 | OK 3370, SCREENED 2428, CONDITION 2202 |
| counter, certified age | 0/5141 | 0.07% | 0 | 3514/3846 (91%) | 0.10 | OK 5141, CONDITION 2228, MARGIN 631 |
| challenge | 123/4997 | 2.93% | 313 | 3231/3871 (83%) | 1.00 | OK 4997, CONDITION 1876, CHAL_EXPIRED 1127 |
| challenge, fixed margin | 0/3792 | 0.10% | 0 | 3231/3871 (83%) | 1.00 | OK 3792, CONDITION 3081, CHAL_EXPIRED 1127 |
| challenge, certified age | 0/4693 | 0.08% | 0 | 3231/3871 (83%) | 1.00 | OK 4693, CONDITION 1876, CHAL_EXPIRED 1127, MARGIN 304 |

## Relay: hostile

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 1205/4659 | 27.14% | 175 | 1810/1821 (99%) | 0.00 | OK 4659, CONDITION 1666 |
| counter, fixed margin | 883/3918 | 23.87% | 175 | 1810/1821 (99%) | 0.00 | OK 3918, CONDITION 2407 |
| counter, screen | 207/2717 | 8.68% | 175 | 1803/1821 (99%) | 0.00 | OK 2717, SCREENED 1942, CONDITION 1666 |
| counter, certified age | 0/2962 | 0.13% | 0 | 1758/1825 (96%) | 0.14 | OK 2962, CONDITION 1655, MARGIN 1310, NO_BOUND 407 |
| challenge | 354/4805 | 8.14% | 74 | 1809/1813 (100%) | 1.00 | OK 4805, CONDITION 1367, CHAL_EXPIRED 432 |
| challenge, fixed margin | 0/3706 | 0.10% | 0 | 1809/1813 (100%) | 1.00 | OK 3706, CONDITION 2466, CHAL_EXPIRED 432 |
| challenge, certified age | 0/4236 | 0.09% | 0 | 1809/1813 (100%) | 1.00 | OK 4236, CONDITION 1367, MARGIN 569, CHAL_EXPIRED 432 |

## Relay: hostile from start

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 2028/4789 | 43.75% | 1096 | 1135/2188 (52%) | 0.00 | OK 4789, CONDITION 1614 |
| counter, fixed margin | 1488/3776 | 40.98% | 1071 | 805/2188 (37%) | 0.00 | OK 3776, CONDITION 2627 |
| counter, screen | 532/1156 | 48.90% | 1049 | 29/2188 (1%) | 0.00 | SCREENED 3633, CONDITION 1614, OK 1156 |
| counter, certified age | 0/1037 | 0.37% | 0 | 213/2194 (10%) | 0.27 | MARGIN 3341, CONDITION 1615, OK 1037, NO_BOUND 372 |
| challenge | 404/2340 | 18.85% | 73 | 0/2105 (0%) | 1.00 | CHAL_EXPIRED 4442, OK 2340 |
| challenge, fixed margin | 0/1718 | 0.22% | 0 | 0/2105 (0%) | 1.00 | CHAL_EXPIRED 4442, OK 1718, CONDITION 622 |
| challenge, certified age | 0/1732 | 0.22% | 0 | 0/2105 (0%) | 1.00 | CHAL_EXPIRED 4442, OK 1732, MARGIN 608 |

