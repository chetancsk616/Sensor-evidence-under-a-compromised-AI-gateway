#!/usr/bin/env bash
# Amendment 3 of SPEC.md: fixed maximum age against certified age, same seeds and settings
# (run in WSL after tests/host/run.sh).
set -euo pipefail
cd "$(dirname "$0")"
CONFIGS="counter, certified age;counter, maximum age 0.5 s;counter, maximum age 2 s;counter, maximum age 5 s;counter, maximum age 10 s"
for v in "sim 100 100" "sim_fast_unknown 200 100" "sim_200 200 200" "sim_50 50 50"; do
    read -r name true_fall told_fall <<< "$v"
    python3 -B tank.py sim --runs 100 --requests 80 --true-fall "$true_fall" --told-fall "$told_fall" \
        --configs "$CONFIGS" --out "results/age_$name" | tail -1
    python3 -B analyze_tank.py "results/age_$name" > /dev/null
    echo "finished $name"
done
