#!/bin/bash
# Resume of the true-rate batch (3 runs per cell) after the USB cable was moved at 23:54 on 2026-12-02. Completed runs are skipped.
cd "$(dirname "$0")/../.."
R=results/monitor_boards_s3_20261202
CFG="counter, certified age;counter, certified age, fail-safe monitor;counter, certified age, adaptive monitor;counter, maximum age 0.5 s"
REL="honest;hostile;hostile from start;evasive;evasive with resets"
python -B hw_tank.py --auth COM12 --sensor COM6 --out $R/batch10_true --runs 3 --requests 60 --true-fall 100 --told-fall 100 --configs "$CFG" --relays "$REL" >> $R/batch10_true.console.log 2>&1
echo "batch10_true resumed run exit $?" >> $R/progress.log
