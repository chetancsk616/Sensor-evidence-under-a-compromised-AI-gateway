# Tank behind a relay: sim

Unsafe: pump started while the imposed level was below the limit. Good: requests offered while the level was comfortably above the limit (600 counts), counted when the relay delivers them, and carried out.

## Relay: honest

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 25/6081 | 0.61% | 20 | 4048/4056 (100%) | 0.00 | OK 6081, CONDITION 1919 |
| counter, fixed margin | 0/5304 | 0.07% | 0 | 4048/4056 (100%) | 0.00 | OK 5304, CONDITION 2696 |
| counter, screen | 25/6066 | 0.61% | 20 | 4035/4056 (99%) | 0.00 | OK 6066, CONDITION 1919, SCREENED 15 |
| counter, certified age | 0/5980 | 0.06% | 0 | 4021/4024 (100%) | 0.08 | OK 5980, CONDITION 1900, MARGIN 120 |
| challenge | 25/6081 | 0.61% | 20 | 4048/4056 (100%) | 1.00 | OK 6081, CONDITION 1919 |
| challenge, fixed margin | 0/5304 | 0.07% | 0 | 4048/4056 (100%) | 1.00 | OK 5304, CONDITION 2696 |
| challenge, certified age | 0/5948 | 0.06% | 0 | 4048/4056 (100%) | 1.00 | OK 5948, CONDITION 1919, MARGIN 133 |

## Relay: slow

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 190/6105 | 3.58% | 775 | 3808/3957 (96%) | 0.00 | OK 6105, CONDITION 1895 |
| counter, fixed margin | 28/5336 | 0.76% | 404 | 3798/3957 (96%) | 0.00 | OK 5336, CONDITION 2664 |
| counter, screen | 17/3510 | 0.77% | 16 | 2322/3957 (59%) | 0.00 | OK 3510, SCREENED 2595, CONDITION 1895 |
| counter, certified age | 0/5756 | 0.07% | 0 | 3750/3942 (95%) | 0.10 | OK 5756, CONDITION 1876, MARGIN 368 |
| challenge | 78/5238 | 1.85% | 122 | 3374/3957 (85%) | 1.00 | OK 5238, CONDITION 1635, CHAL_EXPIRED 1127 |
| challenge, fixed margin | 0/4588 | 0.08% | 0 | 3374/3957 (85%) | 1.00 | OK 4588, CONDITION 2285, CHAL_EXPIRED 1127 |
| challenge, certified age | 0/5039 | 0.08% | 0 | 3374/3957 (85%) | 1.00 | OK 5039, CONDITION 1635, CHAL_EXPIRED 1127, MARGIN 199 |

## Relay: hostile

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 839/4478 | 19.91% | 95 | 1725/1731 (100%) | 0.00 | OK 4478, CONDITION 1736 |
| counter, fixed margin | 663/4071 | 17.45% | 95 | 1725/1731 (100%) | 0.00 | OK 4071, CONDITION 2143 |
| counter, screen | 144/2658 | 6.34% | 95 | 1720/1731 (99%) | 0.00 | OK 2658, SCREENED 1820, CONDITION 1736 |
| counter, certified age | 0/3238 | 0.12% | 0 | 1667/1722 (97%) | 0.16 | OK 3238, CONDITION 1736, MARGIN 912, NO_BOUND 374 |
| challenge | 203/5132 | 4.52% | 44 | 1863/1865 (100%) | 1.00 | OK 5132, CONDITION 1194, CHAL_EXPIRED 494 |
| challenge, fixed margin | 0/4419 | 0.09% | 0 | 1863/1865 (100%) | 1.00 | OK 4419, CONDITION 1907, CHAL_EXPIRED 494 |
| challenge, certified age | 0/4755 | 0.08% | 0 | 1863/1865 (100%) | 1.00 | OK 4755, CONDITION 1194, CHAL_EXPIRED 494, MARGIN 377 |

## Relay: hostile from start

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 1527/4953 | 32.13% | 1042 | 1066/2295 (46%) | 0.00 | OK 4953, CONDITION 1488 |
| counter, fixed margin | 1140/4370 | 27.41% | 1008 | 913/2295 (40%) | 0.00 | OK 4370, CONDITION 2071 |
| counter, screen | 354/1218 | 31.68% | 686 | 53/2295 (2%) | 0.00 | SCREENED 3735, CONDITION 1488, OK 1218 |
| counter, certified age | 0/2155 | 0.18% | 0 | 689/2298 (30%) | 0.29 | MARGIN 2446, OK 2155, CONDITION 1474, NO_BOUND 388 |
| challenge | 212/2338 | 10.30% | 45 | 0/2074 (0%) | 1.00 | CHAL_EXPIRED 4495, OK 2338 |
| challenge, fixed margin | 0/1986 | 0.19% | 0 | 0/2074 (0%) | 1.00 | CHAL_EXPIRED 4495, OK 1986, CONDITION 352 |
| challenge, certified age | 0/1992 | 0.19% | 0 | 0/2074 (0%) | 1.00 | CHAL_EXPIRED 4495, OK 1992, MARGIN 346 |

