cd /mnt/c/Users/cheta/Downloads/esp32-evidence-pilot/system/control
export SEED_BASE=792578055
A0="counter, certified age"; A1="counter, certified age, adaptive monitor"; A2="counter, certified age, persistent monitor"
A3="counter, certified age, persistent monitor x1.25"; A4="challenge, certified age, persistent monitor"
python3 -B adversary_adapt.py --out results/adapt/h4 --true-fall 125 --scale 3 --confirm 100 --configs "$A0;$A1;$A2;$A3;$A4" > results/adapt/h4.log 2>&1
python3 -B adversary_adapt.py --out results/adapt/h7 --true-fall 100 --scale 10 --confirm 300 --configs "$A0;$A2;$A3;$A4" > results/adapt/h7.log 2>&1
echo finished > results/adapt/done.txt
