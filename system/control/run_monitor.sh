#!/usr/bin/env bash
# Amendment 4 of SPEC.md: the rate monitor against certified age and fixed maximum age, same seeds
# and settings (run in WSL after tests/host/run.sh). Simulation only.
#   bash run_monitor.sh [runs per cell]
set -euo pipefail
cd "$(dirname "$0")"
RUNS=${1:-100}
CONFIGS="counter, certified age;counter, certified age, fail-safe monitor;counter, certified age, adaptive monitor"
CONFIGS="$CONFIGS;counter, maximum age 0.5 s;counter, maximum age 0.5 s, fail-safe monitor"
CONFIGS="$CONFIGS;counter, maximum age 2 s;counter, maximum age 5 s;counter, maximum age 10 s"
RELAYS="honest;slow;hostile;hostile from start;evasive;evasive with resets"
for v in "sim 100 100" "sim_fast_unknown 200 100" "sim_200 200 200" "sim_50 50 50"; do
    read -r name true_fall told_fall <<< "$v"
    python3 -B tank.py sim --runs "$RUNS" --requests 80 --true-fall "$true_fall" --told-fall "$told_fall" \
        --configs "$CONFIGS" --relays "$RELAYS" --out "results/monitor_$name" | tail -1
    echo "finished $name"
done
python3 -B analyze_monitor.py results
