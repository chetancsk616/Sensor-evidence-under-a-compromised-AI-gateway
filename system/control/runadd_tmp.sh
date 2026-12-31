cd /mnt/c/Users/cheta/Downloads/esp32-evidence-pilot/system/control
export SEED_BASE=792578055
python3 -B adversary_adapt.py --out results/adapt/h4_addendum --true-fall 125 --scale 3 --confirm 100 --configs "challenge, certified age" > results/adapt/h4_addendum.log 2>&1
