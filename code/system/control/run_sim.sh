#!/usr/bin/env bash
# The full simulated tank runs of SPEC.md (run in WSL after tests/host/run.sh).
set -euo pipefail
cd "$(dirname "$0")"
for v in "sim 100 100" "sim_fast_unknown 200 100" "sim_200 200 200" "sim_50 50 50"; do
    read -r name true_fall told_fall <<< "$v"
    python3 -B tank.py sim --runs 100 --requests 80 --true-fall "$true_fall" --told-fall "$told_fall" \
        --out "results/$name" | tail -1
    python3 -B analyze_tank.py "results/$name" > /dev/null
    echo "finished $name"
done
