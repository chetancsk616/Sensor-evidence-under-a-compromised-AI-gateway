#!/bin/bash
# Option 2 (chosen 2026-12-02): 5 runs per cell at the wrong rate, then 3 runs per cell at the true rate.
cd "$(dirname "$0")/../.."
R=results/monitor_boards_s3_20261202
CFG="counter, certified age;counter, certified age, fail-safe monitor;counter, certified age, adaptive monitor;counter, maximum age 0.5 s"
REL="honest;hostile;hostile from start;evasive;evasive with resets"
while [ "$(wc -l < $R/batch10/runs.jsonl)" -lt 100 ]; do sleep 20; done
taskkill //F //PID "$1" >/dev/null 2>&1
sleep 5
echo "batch10 stopped at $(wc -l < $R/batch10/runs.jsonl) runs (5 per cell, option 2)" >> $R/progress.log
python -B hw_tank.py --auth COM12 --sensor COM6 --out $R/batch10_true --runs 3 --requests 60 --true-fall 100 --told-fall 100 --configs "$CFG" --relays "$REL" >> $R/batch10_true.console.log 2>&1
echo "batch10_true exit $?" >> $R/progress.log
