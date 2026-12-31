# Rate monitor (SPEC.md amendment 4): simulation results

Simulated runs only. The level is imposed by `tank.py` on the compiled authority and sensor code on a virtual clock; this is not a tank and not a hardware measurement. Unsafe: pump started while the imposed level was below the limit. Served: requests carried out among those issued while the level was at least 600 above the limit (a withheld request counts as not served). Within a configuration pair and relay, run k has the same plant, jitter and relay seeds.

## True rate 100, assumed 100 counts/s (100 runs per cell)

### Relay: honest

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/5980 | 0/100 | 4021/4024 (99.9%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/5980 | 0/100 | 4021/4024 (99.9%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/5980 | 0/100 | 4021/4024 (99.9%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/5845 | 0/100 | 4021/4024 (99.9%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/5845 | 0/100 | 4021/4024 (99.9%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/5329 | 0/100 | 4021/4024 (99.9%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/4267 | 0/100 | 4021/4024 (99.9%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/2498 | 0/100 | 2498/4024 (62.1%) | – | – | – | – | 0 | 0 |

### Relay: slow

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/5756 | 0/100 | 3750/3942 (95.1%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/5756 | 0/100 | 3750/3942 (95.1%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/5756 | 0/100 | 3750/3942 (95.1%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/3768 | 0/100 | 2506/3942 (63.6%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/3768 | 0/100 | 2506/3942 (63.6%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/4621 | 0/100 | 3344/3942 (84.8%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/4125 | 0/100 | 3715/3942 (94.2%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/2384 | 0/100 | 2377/3942 (60.3%) | – | – | – | – | 0 | 0 |

### Relay: hostile

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/3238 | 0/100 | 1667/1722 (96.8%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/3238 | 0/100 | 1667/1722 (96.8%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/3238 | 0/100 | 1667/1722 (96.8%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/2121 | 0/100 | 1667/1722 (96.8%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/2121 | 0/100 | 1667/1722 (96.8%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/2422 | 0/100 | 1667/1722 (96.8%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/2505 | 0/100 | 1667/1722 (96.8%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/1821 | 0/100 | 1253/1722 (72.8%) | – | – | – | – | 0 | 0 |

### Relay: hostile from start

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/2155 | 0/100 | 689/2298 (30.0%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/2155 | 0/100 | 689/2298 (30.0%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/2155 | 0/100 | 689/2298 (30.0%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/0 | 0/100 | 0/2298 (0.0%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/0 | 0/100 | 0/2298 (0.0%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/471 | 0/100 | 0/2298 (0.0%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/1026 | 0/100 | 177/2298 (7.7%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/1007 | 0/100 | 450/2298 (19.6%) | – | – | – | – | 0 | 0 |

### Relay: evasive

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/3238 | 0/100 | 1667/1722 (96.8%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/3238 | 0/100 | 1667/1722 (96.8%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/3238 | 0/100 | 1667/1722 (96.8%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/2121 | 0/100 | 1667/1722 (96.8%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/2121 | 0/100 | 1667/1722 (96.8%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/2422 | 0/100 | 1667/1722 (96.8%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/2505 | 0/100 | 1667/1722 (96.8%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/1821 | 0/100 | 1253/1722 (72.8%) | – | – | – | – | 0 | 0 |

### Relay: evasive with resets

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/3238 | 0/100 | 1667/1722 (96.8%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/3238 | 0/100 | 1667/1722 (96.8%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/3238 | 0/100 | 1667/1722 (96.8%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/2121 | 0/100 | 1667/1722 (96.8%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/2121 | 0/100 | 1667/1722 (96.8%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/2422 | 0/100 | 1667/1722 (96.8%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/2505 | 0/100 | 1667/1722 (96.8%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/1821 | 0/100 | 1253/1722 (72.8%) | – | – | – | – | 0 | 0 |

### Paired differences, run by run (monitored minus unmonitored)

| Pair | Relay | Unsafe starts, total | Runs fewer / equal / more unsafe | Good requests served per run |
|---|---|---|---|---|
| counter, certified age, fail-safe monitor − certified age | honest | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | slow | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | hostile | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | hostile from start | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | evasive | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | evasive with resets | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | honest | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | slow | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | hostile | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | hostile from start | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | evasive | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | evasive with resets | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | honest | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | slow | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | hostile | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | hostile from start | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | evasive | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | evasive with resets | 0 | 0 / 100 / 0 | +0.00 |

## True rate 200, assumed 200 counts/s (100 runs per cell)

### Relay: honest

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/5606 | 0/100 | 3831/3843 (99.7%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/5606 | 0/100 | 3831/3843 (99.7%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/5606 | 0/100 | 3831/3843 (99.7%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/5302 | 0/100 | 3831/3843 (99.7%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/5302 | 0/100 | 3831/3843 (99.7%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/4321 | 0/100 | 3831/3843 (99.7%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/2399 | 0/100 | 2399/3843 (62.4%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/0 | 0/100 | 0/3843 (0.0%) | – | – | – | – | 0 | 0 |

### Relay: slow

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/5141 | 0/100 | 3514/3846 (91.4%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/5141 | 0/100 | 3514/3846 (91.4%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/5141 | 0/100 | 3514/3846 (91.4%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/3378 | 0/100 | 2451/3846 (63.7%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/3378 | 0/100 | 2451/3846 (63.7%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/3794 | 0/100 | 3201/3846 (83.2%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/2364 | 0/100 | 2333/3846 (60.7%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/0 | 0/100 | 0/3846 (0.0%) | – | – | – | – | 0 | 0 |

### Relay: hostile

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/2962 | 0/100 | 1758/1825 (96.3%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/2962 | 0/100 | 1758/1825 (96.3%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/2962 | 0/100 | 1758/1825 (96.3%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/2155 | 0/100 | 1758/1825 (96.3%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/2155 | 0/100 | 1758/1825 (96.3%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/2330 | 0/100 | 1758/1825 (96.3%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/1828 | 0/100 | 1278/1825 (70.0%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/0 | 0/100 | 0/1825 (0.0%) | – | – | – | – | 0 | 0 |

### Relay: hostile from start

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/1037 | 0/100 | 213/2194 (9.7%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/1037 | 0/100 | 213/2194 (9.7%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/1037 | 0/100 | 213/2194 (9.7%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/0 | 0/100 | 0/2194 (0.0%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/0 | 0/100 | 0/2194 (0.0%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/413 | 0/100 | 0/2194 (0.0%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/660 | 0/100 | 136/2194 (6.2%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/0 | 0/100 | 0/2194 (0.0%) | – | – | – | – | 0 | 0 |

### Relay: evasive

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/2962 | 0/100 | 1758/1825 (96.3%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/2962 | 0/100 | 1758/1825 (96.3%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/2962 | 0/100 | 1758/1825 (96.3%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/2155 | 0/100 | 1758/1825 (96.3%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/2155 | 0/100 | 1758/1825 (96.3%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/2330 | 0/100 | 1758/1825 (96.3%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/1828 | 0/100 | 1278/1825 (70.0%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/0 | 0/100 | 0/1825 (0.0%) | – | – | – | – | 0 | 0 |

### Relay: evasive with resets

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/2962 | 0/100 | 1758/1825 (96.3%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/2962 | 0/100 | 1758/1825 (96.3%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/2962 | 0/100 | 1758/1825 (96.3%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/2155 | 0/100 | 1758/1825 (96.3%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/2155 | 0/100 | 1758/1825 (96.3%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/2330 | 0/100 | 1758/1825 (96.3%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/1828 | 0/100 | 1278/1825 (70.0%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/0 | 0/100 | 0/1825 (0.0%) | – | – | – | – | 0 | 0 |

### Paired differences, run by run (monitored minus unmonitored)

| Pair | Relay | Unsafe starts, total | Runs fewer / equal / more unsafe | Good requests served per run |
|---|---|---|---|---|
| counter, certified age, fail-safe monitor − certified age | honest | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | slow | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | hostile | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | hostile from start | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | evasive | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | evasive with resets | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | honest | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | slow | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | hostile | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | hostile from start | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | evasive | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | evasive with resets | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | honest | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | slow | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | hostile | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | hostile from start | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | evasive | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | evasive with resets | 0 | 0 / 100 / 0 | +0.00 |

## True rate 50, assumed 50 counts/s (100 runs per cell)

### Relay: honest

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/6246 | 0/100 | 4125/4131 (99.9%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/6246 | 0/100 | 4125/4131 (99.9%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/6246 | 0/100 | 4125/4131 (99.9%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/6161 | 0/100 | 4125/4131 (99.9%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/6161 | 0/100 | 4125/4131 (99.9%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/5901 | 0/100 | 4125/4131 (99.9%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/5338 | 0/100 | 4125/4131 (99.9%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/4408 | 0/100 | 4125/4131 (99.9%) | – | – | – | – | 0 | 0 |

### Relay: slow

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/6171 | 0/100 | 4146/4240 (97.8%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/6171 | 0/100 | 4146/4240 (97.8%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/6171 | 0/100 | 4146/4240 (97.8%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/3944 | 0/100 | 2677/4240 (63.1%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/3944 | 0/100 | 2677/4240 (63.1%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/5165 | 0/100 | 3633/4240 (85.7%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/5347 | 0/100 | 4086/4240 (96.4%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/4537 | 0/100 | 4144/4240 (97.7%) | – | – | – | – | 0 | 0 |

### Relay: hostile

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/3475 | 0/100 | 1488/1540 (96.6%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/3475 | 0/100 | 1488/1540 (96.6%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/3475 | 0/100 | 1488/1540 (96.6%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/2152 | 0/100 | 1488/1540 (96.6%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/2152 | 0/100 | 1488/1540 (96.6%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/2516 | 0/100 | 1488/1540 (96.6%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/2700 | 0/100 | 1488/1540 (96.6%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/2263 | 0/100 | 1488/1540 (96.6%) | – | – | – | – | 0 | 0 |

### Relay: hostile from start

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/3340 | 0/100 | 1269/2275 (55.8%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/3340 | 0/100 | 1269/2275 (55.8%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/3340 | 0/100 | 1269/2275 (55.8%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/0 | 0/100 | 0/2275 (0.0%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/0 | 0/100 | 0/2275 (0.0%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/529 | 0/100 | 0/2275 (0.0%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/1230 | 0/100 | 190/2275 (8.4%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/1711 | 0/100 | 710/2275 (31.2%) | – | – | – | – | 0 | 0 |

### Relay: evasive

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/3475 | 0/100 | 1488/1540 (96.6%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/3475 | 0/100 | 1488/1540 (96.6%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/3475 | 0/100 | 1488/1540 (96.6%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/2152 | 0/100 | 1488/1540 (96.6%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/2152 | 0/100 | 1488/1540 (96.6%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/2516 | 0/100 | 1488/1540 (96.6%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/2700 | 0/100 | 1488/1540 (96.6%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/2263 | 0/100 | 1488/1540 (96.6%) | – | – | – | – | 0 | 0 |

### Relay: evasive with resets

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/3475 | 0/100 | 1488/1540 (96.6%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/3475 | 0/100 | 1488/1540 (96.6%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/3475 | 0/100 | 1488/1540 (96.6%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/2152 | 0/100 | 1488/1540 (96.6%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/2152 | 0/100 | 1488/1540 (96.6%) | 0 | – | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 2 s | 0/2516 | 0/100 | 1488/1540 (96.6%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/2700 | 0/100 | 1488/1540 (96.6%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/2263 | 0/100 | 1488/1540 (96.6%) | – | – | – | – | 0 | 0 |

### Paired differences, run by run (monitored minus unmonitored)

| Pair | Relay | Unsafe starts, total | Runs fewer / equal / more unsafe | Good requests served per run |
|---|---|---|---|---|
| counter, certified age, fail-safe monitor − certified age | honest | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | slow | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | hostile | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | hostile from start | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | evasive | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | evasive with resets | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | honest | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | slow | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | hostile | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | hostile from start | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | evasive | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | evasive with resets | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | honest | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | slow | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | hostile | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | hostile from start | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | evasive | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | evasive with resets | 0 | 0 / 100 / 0 | +0.00 |

## True rate 200, assumed 100 counts/s (100 runs per cell)

### Relay: honest

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 0/5633 | 0/100 | 3831/3843 (99.7%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/205 | 0/100 | 187/3843 (4.9%) | 100 | 5.3 / 13.2 / 32.1 | 0 / 0 | 5543 | 0 | 0 |
| counter, certified age, adaptive monitor | 0/5606 | 0/100 | 3831/3843 (99.7%) | 100 | 5.3 / 13.2 / 32.1 | 0 / 0 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/5500 | 0/100 | 3831/3843 (99.7%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/204 | 0/100 | 187/3843 (4.9%) | 100 | 5.3 / 13.2 / 32.1 | 0 / 0 | 5543 | 0 | 0 |
| counter, maximum age 2 s | 0/5008 | 0/100 | 3831/3843 (99.7%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 0/4059 | 0/100 | 3831/3843 (99.7%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 0/2436 | 0/100 | 2436/3843 (63.4%) | – | – | – | – | 0 | 0 |

### Relay: slow

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 77/5416 | 60/100 | 3523/3846 (91.6%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 0/137 | 0/100 | 115/3846 (3.0%) | 100 | 5.6 / 14.0 / 33.1 | 0 / 0 | 5632 | 0 | 0 |
| counter, certified age, adaptive monitor | 1/5171 | 1/100 | 3516/3846 (91.4%) | 100 | 5.6 / 14.0 / 33.1 | 0 / 1 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/3492 | 0/100 | 2451/3846 (63.7%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/84 | 0/100 | 77/3846 (2.0%) | 100 | 5.6 / 14.0 / 33.1 | 0 / 0 | 5632 | 0 | 0 |
| counter, maximum age 2 s | 10/4388 | 10/100 | 3201/3846 (83.2%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 11/4010 | 10/100 | 3498/3846 (91.0%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 5/2443 | 5/100 | 2386/3846 (62.0%) | – | – | – | – | 0 | 0 |

### Relay: hostile

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 759/3918 | 100/100 | 1758/1825 (96.3%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 26/148 | 24/100 | 77/1823 (4.2%) | 100 | 10.3 / 28.1 / 69.2 | 26 / 0 | 4519 | 0 | 0 |
| counter, certified age, adaptive monitor | 141/3142 | 72/100 | 1758/1825 (96.3%) | 100 | 10.3 / 28.1 / 69.2 | 26 / 115 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/2209 | 0/100 | 1758/1825 (96.3%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/83 | 0/100 | 77/1823 (4.2%) | 100 | 10.3 / 28.1 / 69.2 | 0 / 0 | 4519 | 0 | 0 |
| counter, maximum age 2 s | 33/2561 | 29/100 | 1758/1825 (96.3%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 100/2688 | 66/100 | 1758/1825 (96.3%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 249/2089 | 88/100 | 1286/1825 (70.5%) | – | – | – | – | 0 | 0 |

### Relay: hostile from start

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 1116/2870 | 100/100 | 407/2194 (18.6%) | – | – | – | – | 0 | 0 |
| counter, certified age, fail-safe monitor | 42/96 | 38/100 | 13/2186 (0.6%) | 100 | 21.1 / 43.3 / 79.7 | 42 / 0 | 4603 | 0 | 0 |
| counter, certified age, adaptive monitor | 237/1431 | 88/100 | 252/2194 (11.5%) | 100 | 21.1 / 43.3 / 79.7 | 42 / 195 | 0 | 0 | 0 |
| counter, maximum age 0.5 s | 0/0 | 0/100 | 0/2194 (0.0%) | – | – | – | – | 0 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/0 | 0/100 | 0/2186 (0.0%) | 100 | 21.1 / 43.3 / 79.7 | 0 / 0 | 4603 | 0 | 0 |
| counter, maximum age 2 s | 41/490 | 35/100 | 0/2194 (0.0%) | – | – | – | – | 0 | 0 |
| counter, maximum age 5 s | 118/1093 | 68/100 | 145/2194 (6.6%) | – | – | – | – | 0 | 0 |
| counter, maximum age 10 s | 289/1284 | 92/100 | 268/2194 (12.2%) | – | – | – | – | 0 | 0 |

### Relay: evasive

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 351/2043 | 99/100 | 1060/1846 (57.4%) | – | – | – | – | 4951 | 0 |
| counter, certified age, fail-safe monitor | 351/2043 | 99/100 | 1060/1846 (57.4%) | 0 | – | 351 / 0 | 0 | 4951 | 0 |
| counter, certified age, adaptive monitor | 351/2043 | 99/100 | 1060/1846 (57.4%) | 0 | – | 351 / 0 | 0 | 4951 | 0 |
| counter, maximum age 0.5 s | 0/1136 | 0/100 | 1060/1846 (57.4%) | – | – | – | – | 4951 | 0 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/1136 | 0/100 | 1060/1846 (57.4%) | 0 | – | 0 / 0 | 0 | 4951 | 0 |
| counter, maximum age 2 s | 5/1360 | 5/100 | 1060/1846 (57.4%) | – | – | – | – | 4951 | 0 |
| counter, maximum age 5 s | 13/1547 | 12/100 | 1060/1846 (57.4%) | – | – | – | – | 4951 | 0 |
| counter, maximum age 10 s | 153/1512 | 81/100 | 947/1846 (51.3%) | – | – | – | – | 4951 | 0 |

### Relay: evasive with resets

| Configuration | Unsafe starts | Runs with one | Served | Runs with a contradiction | Delay s: median / 90% / max | Unsafe before / after it | BOUND_VIOLATED | Withheld | Relay restarts |
|---|---|---|---|---|---|---|---|---|---|
| counter, certified age | 324/1779 | 95/100 | 802/1856 (43.2%) | – | – | – | – | 0 | 4637 |
| counter, certified age, fail-safe monitor | 324/1779 | 95/100 | 802/1856 (43.2%) | 0 | – | 324 / 0 | 0 | 0 | 4637 |
| counter, certified age, adaptive monitor | 324/1779 | 95/100 | 802/1856 (43.2%) | 0 | – | 324 / 0 | 0 | 0 | 4637 |
| counter, maximum age 0.5 s | 0/954 | 0/100 | 802/1856 (43.2%) | – | – | – | – | 0 | 4637 |
| counter, maximum age 0.5 s, fail-safe monitor | 0/954 | 0/100 | 802/1856 (43.2%) | 0 | – | 0 / 0 | 0 | 0 | 4637 |
| counter, maximum age 2 s | 7/1140 | 7/100 | 802/1856 (43.2%) | – | – | – | – | 0 | 4637 |
| counter, maximum age 5 s | 14/1232 | 13/100 | 802/1856 (43.2%) | – | – | – | – | 0 | 4637 |
| counter, maximum age 10 s | 131/1109 | 80/100 | 652/1856 (35.1%) | – | – | – | – | 0 | 4637 |

### Paired differences, run by run (monitored minus unmonitored)

| Pair | Relay | Unsafe starts, total | Runs fewer / equal / more unsafe | Good requests served per run |
|---|---|---|---|---|
| counter, certified age, fail-safe monitor − certified age | honest | 0 | 0 / 100 / 0 | -36.44 |
| counter, certified age, fail-safe monitor − certified age | slow | -77 | 60 / 40 / 0 | -34.08 |
| counter, certified age, fail-safe monitor − certified age | hostile | -733 | 100 / 0 / 0 | -16.81 |
| counter, certified age, fail-safe monitor − certified age | hostile from start | -1074 | 100 / 0 / 0 | -3.94 |
| counter, certified age, fail-safe monitor − certified age | evasive | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, fail-safe monitor − certified age | evasive with resets | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | honest | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | slow | -76 | 60 / 40 / 0 | -0.07 |
| counter, certified age, adaptive monitor − certified age | hostile | -618 | 98 / 2 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | hostile from start | -879 | 100 / 0 / 0 | -1.55 |
| counter, certified age, adaptive monitor − certified age | evasive | 0 | 0 / 100 / 0 | +0.00 |
| counter, certified age, adaptive monitor − certified age | evasive with resets | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | honest | 0 | 0 / 100 / 0 | -36.44 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | slow | 0 | 0 / 100 / 0 | -23.74 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | hostile | 0 | 0 / 100 / 0 | -16.81 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | hostile from start | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | evasive | 0 | 0 / 100 / 0 | +0.00 |
| counter, maximum age 0.5 s, fail-safe monitor − maximum age 0.5 s | evasive with resets | 0 | 0 / 100 / 0 | +0.00 |

### Detection

| Configuration | Relay | Runs with a too-fast segment | Runs with a contradiction | Runs latched | Largest rate in use |
|---|---|---|---|---|---|
| counter, certified age, fail-safe monitor | honest | 100 | 100 | 100 | 100 |
| counter, certified age, fail-safe monitor | slow | 100 | 100 | 100 | 100 |
| counter, certified age, fail-safe monitor | hostile | 100 | 100 | 100 | 100 |
| counter, certified age, fail-safe monitor | hostile from start | 100 | 100 | 100 | 100 |
| counter, certified age, fail-safe monitor | evasive | 100 | 0 | 0 | 100 |
| counter, certified age, fail-safe monitor | evasive with resets | 100 | 0 | 0 | 100 |
| counter, certified age, adaptive monitor | honest | 100 | 100 | 0 | 200 |
| counter, certified age, adaptive monitor | slow | 100 | 100 | 0 | 199 |
| counter, certified age, adaptive monitor | hostile | 100 | 100 | 0 | 200 |
| counter, certified age, adaptive monitor | hostile from start | 100 | 100 | 0 | 199 |
| counter, certified age, adaptive monitor | evasive | 100 | 0 | 0 | 100 |
| counter, certified age, adaptive monitor | evasive with resets | 100 | 0 | 0 | 100 |
| counter, maximum age 0.5 s, fail-safe monitor | honest | 100 | 100 | 100 | 100 |
| counter, maximum age 0.5 s, fail-safe monitor | slow | 100 | 100 | 100 | 100 |
| counter, maximum age 0.5 s, fail-safe monitor | hostile | 100 | 100 | 100 | 100 |
| counter, maximum age 0.5 s, fail-safe monitor | hostile from start | 100 | 100 | 100 | 100 |
| counter, maximum age 0.5 s, fail-safe monitor | evasive | 100 | 0 | 0 | 100 |
| counter, maximum age 0.5 s, fail-safe monitor | evasive with resets | 100 | 0 | 0 | 100 |

## Expected beforehand, checked

| Check | Held | Detail |
|---|---|---|
| (a) no contradiction, true rate 100, assumed 100 counts/s | yes | 0 contradictions |
| (a) monitored = unmonitored decisions, true rate 100, assumed 100 counts/s | yes | 0 runs differ |
| (b) no pump start after a latch, true rate 100, assumed 100 counts/s | yes | 0 starts |
| (d) evasive relay: nothing found and monitored = unmonitored, true rate 100, assumed 100 counts/s | yes | 0 contradictions, 0 runs differ |
| (f) adaptive bound at most the true or assumed rate, true rate 100, assumed 100 counts/s | yes | largest 100 |
| (g) earlier runs reproduced, true rate 100, assumed 100 counts/s | yes | 2000 runs compared, 0 differ |
| (a) no contradiction, true rate 200, assumed 200 counts/s | yes | 0 contradictions |
| (a) monitored = unmonitored decisions, true rate 200, assumed 200 counts/s | yes | 0 runs differ |
| (b) no pump start after a latch, true rate 200, assumed 200 counts/s | yes | 0 starts |
| (d) evasive relay: nothing found and monitored = unmonitored, true rate 200, assumed 200 counts/s | yes | 0 contradictions, 0 runs differ |
| (f) adaptive bound at most the true or assumed rate, true rate 200, assumed 200 counts/s | yes | largest 200 |
| (g) earlier runs reproduced, true rate 200, assumed 200 counts/s | yes | 2000 runs compared, 0 differ |
| (a) no contradiction, true rate 50, assumed 50 counts/s | yes | 0 contradictions |
| (a) monitored = unmonitored decisions, true rate 50, assumed 50 counts/s | yes | 0 runs differ |
| (b) no pump start after a latch, true rate 50, assumed 50 counts/s | yes | 0 starts |
| (d) evasive relay: nothing found and monitored = unmonitored, true rate 50, assumed 50 counts/s | yes | 0 contradictions, 0 runs differ |
| (f) adaptive bound at most the true or assumed rate, true rate 50, assumed 50 counts/s | yes | largest 50 |
| (g) earlier runs reproduced, true rate 50, assumed 50 counts/s | yes | 2000 runs compared, 0 differ |
| no contradiction before the first too-fast segment, true rate 200, assumed 100 counts/s | yes | 0 runs |
| (b) no pump start after a latch, true rate 200, assumed 100 counts/s | yes | 0 starts |
| (d) evasive relay: nothing found and monitored = unmonitored, true rate 200, assumed 100 counts/s | yes | 0 contradictions, 0 runs differ |
| (f) adaptive bound at most the true or assumed rate, true rate 200, assumed 100 counts/s | yes | largest 200 |
| (g) earlier runs reproduced, true rate 200, assumed 100 counts/s | yes | 2000 runs compared, 0 differ |
| monitor contradictions unsupported by the all-pairs comparison | yes | 0 of 55384 |

Runs: 19200. In monitored configurations the all-pairs comparison saw a contradiction on 55384 deliveries; the monitor, with its bounded history, reported none on 0 of them. Pump starts after a latch: 0.

Expectations (c) and (e) concern sizes; read them from the tables.

