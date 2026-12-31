#!/bin/bash
# Runs all batches in order (E1 first). Stop after E1 if its report says no flags (see PREREG decision rules).
# Needs PILOT_WIFI_PASS in the environment. Board IP/SSID are passed as arguments.
PORT=${PORT:-COM15}; IP=10.168.55.181; SSID=chetan
cd "$(dirname "$0")/.."

run() {  # adc rate core
  echo "start adc=$1 rate=$2 core=$3: $(date)"
  python -u gateway/run_batch.py --port $PORT --esp-ip $IP --ssid $SSID --adc $1 --rate $2 --seconds 30 --runs 30 --core $3
  rc=$?
  echo "end adc=$1 rate=$2 core=$3 exit=$rc: $(date)"
  [ $rc -eq 0 ] || { echo "queue stopped: batch failed"; exit $rc; }
}
run adc1 1000 1      # E1 (the real experiment)
run adc2 1000 1      # E2 positive control
run adc1 1000 0      # E1, other core
run adc2 1000 0      # E2, other core
run adc1 100 1       # E1, secondary rate
echo "queue done: $(date)"
