"""Capture the on-chip module tests from a board that has firmware/selftest flashed.

    python selftest.py --port COM6 --out ../results/hardware/selftest_board1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from links import SerialLink  # noqa: E402

RESULT = re.compile(r"^.*?:\d+:(test_\w+):(PASS|FAIL|IGNORE)(?::\s*(.*))?$")
SUMMARY = re.compile(r"^(\d+) Tests (\d+) Failures (\d+) Ignored")


def parse(lines: list[str]) -> dict:
    tests, costs, summary = [], {}, None
    for line in lines:
        if m := RESULT.match(line):
            tests.append({"name": m[1], "result": m[2], "message": m[3] or ""})
        elif line.startswith("COST,"):
            _, name, value = line.split(",", 2)
            costs[name] = int(value)
        elif m := SUMMARY.match(line):
            summary = {"tests": int(m[1]), "failures": int(m[2]), "ignored": int(m[3])}
    return {"tests": tests, "costs": costs, "summary": summary}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", required=True)
    ap.add_argument("--out", required=True, help="output path without extension")
    args = ap.parse_args()
    link = SerialLink(args.port)

    def pulse(s):
        s.dtr = False
        s.rts = True
        time.sleep(0.1)
        s.reset_input_buffer()
        s.rts = False
    link._guard(pulse)
    lines = link._read_until(lambda l: l.startswith("SELFTEST,done"), 60)
    result = parse(lines)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    for t in result["tests"]:
        print(f"{t['result']:6} {t['name']} {t['message']}")
    for name, value in result["costs"].items():
        print(f"       {name} = {value}")
    summary = result["summary"]
    print(summary)
    sys.exit(0 if summary and summary["failures"] == 0 else 1)


if __name__ == "__main__":
    main()
