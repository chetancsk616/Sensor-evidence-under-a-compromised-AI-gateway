# Tank behind a relay: boards

Unsafe: pump started while the imposed level was below the limit. Good: requests offered while the level was comfortably above the limit (600 counts), counted when the relay delivers them, and carried out.

## Relay: honest

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 0/52 | 6.88% | 0 | 33/33 (100%) | 0.00 | OK 52, CONDITION 8 |
| counter, fixed margin | 0/37 | 9.41% | 0 | 31/31 (100%) | 0.00 | OK 37, CONDITION 23 |
| counter, screen | 1/54 | 9.77% | 7 | 37/37 (100%) | 0.00 | OK 54, CONDITION 6 |
| counter, certified age | 0/44 | 8.03% | 0 | 30/30 (100%) | 0.08 | OK 44, CONDITION 14, MARGIN 2 |
| challenge | 0/42 | 8.38% | 0 | 23/23 (100%) | 1.00 | OK 42, CONDITION 18 |
| challenge, fixed margin | 0/37 | 9.41% | 0 | 31/31 (100%) | 1.00 | OK 37, CONDITION 23 |
| challenge, certified age | 0/46 | 7.71% | 0 | 31/31 (100%) | 1.00 | OK 46, CONDITION 12, MARGIN 2 |

## Relay: slow

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 0/51 | 7.00% | 0 | 24/25 (96%) | 0.00 | OK 51, CONDITION 9 |
| counter, fixed margin | 0/43 | 8.20% | 0 | 25/26 (96%) | 0.00 | OK 43, CONDITION 17 |
| counter, screen | 0/36 | 9.64% | 0 | 18/26 (69%) | 0.00 | OK 36, SCREENED 14, CONDITION 10 |
| counter, certified age | 0/48 | 7.41% | 0 | 31/31 (100%) | 0.10 | OK 48, CONDITION 10, MARGIN 2 |
| challenge | 0/46 | 7.71% | 0 | 21/25 (84%) | 1.00 | OK 46, CHAL_EXPIRED 8, CONDITION 6 |
| challenge, fixed margin | 0/40 | 8.76% | 0 | 21/25 (84%) | 1.00 | OK 40, CONDITION 12, CHAL_EXPIRED 8 |
| challenge, certified age | 0/46 | 7.71% | 0 | 21/25 (84%) | 1.00 | OK 46, CHAL_EXPIRED 8, CONDITION 5, MARGIN 1 |

## Relay: hostile

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 5/34 | 30.13% | 25 | 9/9 (100%) | 0.00 | OK 34, CONDITION 13 |
| counter, fixed margin | 4/30 | 29.68% | 31 | 8/8 (100%) | 0.00 | OK 30, CONDITION 17 |
| counter, screen | 2/23 | 26.80% | 22 | 8/8 (100%) | 0.00 | OK 23, CONDITION 14, SCREENED 10 |
| counter, certified age | 0/34 | 10.15% | 0 | 21/21 (100%) | 0.15 | OK 34, MARGIN 8, CONDITION 8, NO_BOUND 2 |
| challenge | 0/28 | 12.06% | 0 | 12/12 (100%) | 1.00 | OK 28, CONDITION 13, CHAL_EXPIRED 10 |
| challenge, fixed margin | 0/31 | 11.03% | 0 | 12/12 (100%) | 1.00 | OK 30, CONDITION 12, CHAL_EXPIRED 7, LOST 1 |
| challenge, certified age | 0/35 | 9.89% | 0 | 12/12 (100%) | 1.00 | OK 35, CONDITION 9, CHAL_EXPIRED 5, MARGIN 1 |

## Relay: hostile from start

| Configuration | Unsafe pulses | Upper 95% limit | Worst deficit (counts) | Good requests served | Challenges per request | Most common answers |
|---|---|---|---|---|---|---|
| counter | 13/39 | 49.02% | 679 | 9/21 (43%) | 0.00 | OK 36, CONDITION 9, LOST 6 |
| counter, fixed margin | 12/35 | 50.85% | 453 | 8/21 (38%) | 0.00 | OK 30, CONDITION 12, LOST 7 |
| counter, screen | 2/10 | 50.98% | 104 | 0/20 (0%) | 0.00 | SCREENED 24, OK 10, CONDITION 10, LOST 5 |
| counter, certified age | 0/18 | 17.59% | 0 | 3/14 (21%) | 0.32 | MARGIN 21, OK 17, CONDITION 7, NO_BOUND 2 |
| challenge | 2/11 | 47.70% | 24 | 0/15 (0%) | 1.00 | CHAL_EXPIRED 37, OK 11 |
| challenge, fixed margin | 0/10 | 27.75% | 0 | 0/16 (0%) | 1.00 | CHAL_EXPIRED 31, OK 9, LOST 6, CONDITION 3 |
| challenge, certified age | 0/10 | 27.75% | 0 | 0/16 (0%) | 1.00 | CHAL_EXPIRED 39, OK 10, LOST 3, MARGIN 1 |

## All relays together

| Configuration | Unsafe pulses | Upper 95% limit | Challenges per request |
|---|---|---|---|
| counter | 18/176 | 15.59% | 0.00 |
| counter, fixed margin | 16/145 | 17.17% | 0.00 |
| counter, screen | 5/123 | 9.16% | 0.00 |
| counter, certified age | 0/144 | 2.60% | 0.16 |
| challenge | 2/127 | 5.56% | 1.00 |
| challenge, fixed margin | 0/118 | 3.15% | 1.00 |
| challenge, certified age | 0/137 | 2.73% | 1.00 |

Boards: 28 runs. In 9 of them every firing request was also checked against the actuator wire: 30 replies lost on the serial link (the wire then decided), 0 replies that disagreed with the wire. The other 19 runs had no link fault, and pulses were taken from the replies. Runs started again after a link fault: 11.

