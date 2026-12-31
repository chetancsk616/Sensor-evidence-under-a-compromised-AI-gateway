#!/bin/bash
# Repeated board runs, 10 per cell. Resumable: completed runs are skipped when repeated.
cd "$(dirname "$0")/../.."
R=results/monitor_boards_s3_20261202
CFG="counter, certified age;counter, certified age, fail-safe monitor;counter, certified age, adaptive monitor;counter, maximum age 0.5 s"
REL="honest;hostile;hostile from start;evasive;evasive with resets"
python -B hw_tank.py --auth COM12 --sensor COM6 --out $R/batch10 --runs 10 --requests 60 --true-fall 200 --told-fall 100 --configs "$CFG" --relays "$REL" >> $R/batch10.console.log 2>&1
echo "batch10 exit $?" >> $R/progress.log
python -B hw_tank.py --auth COM12 --sensor COM6 --out $R/batch10_true --runs 10 --requests 60 --true-fall 100 --told-fall 100 --configs "$CFG" --relays "$REL" >> $R/batch10_true.console.log 2>&1
echo "batch10_true exit $?" >> $R/progress.log
