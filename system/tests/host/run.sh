#!/usr/bin/env bash
# Builds and runs the PC tests module by module (Linux or WSL, needs gcc and ESP-IDF's mbedTLS).
#   bash run.sh [--fuzz N] [--mbedtls DIR]
# Output: system/build-host/report/  (module_results.csv, crash.csv, coverage.txt, fuzz.txt, logs)
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
SYS=$(cd "$HERE/../.." && pwd)
OUT="$SYS/build-host"
REPORT="$OUT/report"
MBED=/mnt/c/Espressif/frameworks/esp-idf-v5.3.1/components/mbedtls/mbedtls
FUZZ=20000
while [ $# -gt 0 ]; do
    case "$1" in
        --fuzz) FUZZ=$2; shift 2 ;;
        --mbedtls) MBED=$2; shift 2 ;;
        *) echo "unknown option $1"; exit 2 ;;
    esac
done

mkdir -p "$OUT/mbed" "$OUT/cov" "$OUT/san" "$OUT/lib" "$REPORT"
rm -f "$OUT"/cov/*.gcda "$REPORT"/*

# mbedTLS: built once.
if [ ! -f "$OUT/mbed/libmbed.a" ]; then
    echo "building mbedTLS (first run only)..."
    ls "$MBED"/library/*.c | xargs -P "$(nproc)" -I{} sh -c \
        'gcc -O2 -fPIC -w -I"$1/include" -I"$1/library" -c "$2" -o "$3/$(basename "$2" .c).o"' _ "$MBED" {} "$OUT/mbed"
    ar rcs "$OUT/mbed/libmbed.a" "$OUT"/mbed/*.o
fi

CORE="$SYS/components/core"
SUITE="$SYS/components/suite"
SRC=("$CORE"/src/*.c "$SUITE"/src/*.c)
INC=(-I"$CORE/include" -I"$SUITE/include" -I"$HERE" -I"$MBED/include")
WARN=(-std=c11 -D_POSIX_C_SOURCE=200809L -Wall -Wextra -Werror -Wshadow -Wconversion -Wno-sign-conversion)

# Production sources: compiled once with coverage, once with sanitizers. Warnings are errors.
for f in "${SRC[@]}"; do
    n=$(basename "$f" .c)
    gcc "${WARN[@]}" "${INC[@]}" -g -O0 --coverage -c "$f" -o "$OUT/cov/$n.o"
done

fail=0
echo "module,cases,checks,failed" > "$REPORT/module_results.csv"
record() { # name, log, exit status
    local row
    if row=$(grep '^RESULT,' "$2" | cut -d, -f3-); then
        echo "$1,$row" >> "$REPORT/module_results.csv"
    else
        echo "$1,0,0,crashed" >> "$REPORT/module_results.csv"
    fi
    if [ "$3" -ne 0 ]; then fail=1; echo "FAILED: $1 (see $2)"; grep -E 'FAIL|ERROR|runtime error' "$2" | head -20; fi
}

for t in codec msg state freshness policy suite authority sensor crash screen certify ratemon; do
    extra=()
    case "$t" in authority | sensor | crash | screen | certify | ratemon) extra=("$HERE/sim.c") ;; esac
    gcc -std=c11 -D_POSIX_C_SOURCE=200809L -g -O0 -Wall -Wextra -Wno-unused-function --coverage "${INC[@]}" \
        "$HERE/test_$t.c" "${extra[@]}" "$OUT"/cov/*.o "$OUT/mbed/libmbed.a" -lm -o "$OUT/test_$t"
    set +e
    (cd "$OUT" && "./test_$t") > "$REPORT/$t.log" 2>&1
    rc=$?
    set -e
    record "$t" "$REPORT/$t.log" $rc
done
grep '^CRASH,' "$REPORT/crash.log" | cut -d, -f2- > "$REPORT/crash.csv" || true

# Coverage of the production sources by the unit and integration tests above.
(
    cd "$OUT/cov"
    for f in "${SRC[@]}"; do
        gcov -b -o . "$f" 2>/dev/null | awk -v n="$(basename "$f")" '
            /^File/ { keep = index($0, n "\x27") > 0 }
            keep && /^Lines executed/ { sub(/.*:/, ""); l = $0 }
            keep && /^Branches executed/ { sub(/.*:/, ""); b = $0 }
            keep && /^Taken at least once/ { sub(/.*:/, ""); t = $0; exit }
            END { printf "%-14s lines %-14s branches executed %-14s taken %s\n", n, l, b, t }'
    done
) > "$REPORT/coverage.txt"

# The same tests again under AddressSanitizer and UndefinedBehaviorSanitizer, then the fuzzer.
SAN=(-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer)
for t in codec msg state freshness policy suite authority sensor crash screen certify ratemon; do
    gcc -std=c11 -D_POSIX_C_SOURCE=200809L -g -O1 -w "${SAN[@]}" "${INC[@]}" "$HERE/test_$t.c" "$HERE/sim.c" \
        "${SRC[@]}" "$OUT/mbed/libmbed.a" -lm -o "$OUT/san/test_$t"
    set +e
    "$OUT/san/test_$t" > "$REPORT/san_$t.log" 2>&1
    rc=$?
    set -e
    record "sanitized_$t" "$REPORT/san_$t.log" $rc
done

gcc -std=c11 -D_POSIX_C_SOURCE=200809L -g -O2 -w "${SAN[@]}" "${INC[@]}" "$HERE/fuzz.c" "$HERE/sim.c" "${SRC[@]}" \
    "$OUT/mbed/libmbed.a" -o "$OUT/san/fuzz"
set +e
"$OUT/san/fuzz" "$FUZZ" > "$REPORT/fuzz.txt" 2>&1
rc=$?
set -e
record fuzz "$REPORT/fuzz.txt" $rc

# Shared library for the Python simulator and state-space explorer.
gcc "${WARN[@]}" -Wno-conversion -O2 -fPIC -shared "${INC[@]}" "$HERE/sim.c" "$HERE/simlib.c" "${SRC[@]}" \
    "$OUT/mbed/libmbed.a" -o "$OUT/lib/libsim.so"

echo
column -t -s, "$REPORT/module_results.csv"
echo
cat "$REPORT/coverage.txt"
echo
grep '^FUZZ,' "$REPORT/fuzz.txt" || true
[ $fail -eq 0 ] && echo "ALL PC TESTS PASSED" || echo "SOME TESTS FAILED"
exit $fail
