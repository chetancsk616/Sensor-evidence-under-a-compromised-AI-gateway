"""E3: is the RNG predictable right after reset when no entropy source is enabled?

A statistical randomness battery cannot answer this: pseudo-random output looks random.
What matters for nonces is whether outputs REPEAT or are predictable across resets, so this
script resets the board many times and checks for repeated words and repeated sequences.

Phase A (always): the 16 'BOOT,rng_early' words printed before Wi-Fi/entropy is enabled.
Phase B (if --ssid given): after reset, bring Wi-Fi up, then read 16 words with `rng`.

  python rng_reset_test.py --port COM6 --resets 100 [--ssid MyAP --password ...]
"""
from __future__ import annotations

import argparse
import csv
import os
from collections import Counter
from pathlib import Path

from pilot_common import ROOT, Board


def summarize(name: str, seqs: list[list[int]]) -> list[str]:
    flat = [w for s in seqs for w in s]
    cnt = Counter(flat)
    dup_words = sum(c - 1 for c in cnt.values() if c > 1)
    seq_cnt = Counter(tuple(s) for s in seqs)
    dup_seqs = sum(c - 1 for c in seq_cnt.values() if c > 1)
    first_cnt = Counter(s[0] for s in seqs)
    dup_first = sum(c - 1 for c in first_cnt.values() if c > 1)
    ones = sum(bin(w).count("1") for w in flat) / (32 * len(flat))
    t = len(flat)
    expected_dups = t * (t - 1) / 2 / 2**32
    return [
        f"[{name}] boots={len(seqs)} words={t}",
        f"  repeated words: {dup_words} (expected for ideal 32-bit RNG: ~{expected_dups:.4f})",
        f"  repeated whole sequences: {dup_seqs}; repeated first words: {dup_first}",
        f"  fraction of 1-bits: {ones:.4f} (ideal 0.5)",
        "  NOTE: repeats/predictability matter; 'looks random' does not show entropy.",
    ]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", required=True)
    ap.add_argument("--resets", type=int, default=100)
    ap.add_argument("--ssid")
    ap.add_argument("--password", default=os.environ.get("PILOT_WIFI_PASS", ""))
    ap.add_argument("--out", default=str(ROOT / "runs" / "rng_reset.csv"))
    a = ap.parse_args()

    early, late = [], []
    with Board(a.port) as b:
        for i in range(a.resets):
            lines = b.hard_reset()
            e = [l for l in lines if l.startswith("BOOT,rng_early")]
            if e:
                early.append([int(x, 16) for x in e[0].split(",")[2:]])
            if a.ssid:
                cmd = f'wifi on "{a.ssid}"' + (f' "{a.password}"' if a.password else "")
                b.cmd(cmd, timeout=40)
                out = b.cmd(f"rng 16 radio_{i}")
                late.append([int(l[2:], 16) for l in out if l.startswith("R,")])
            print(f"reset {i + 1}/{a.resets}", end="\r")
    print()

    report = summarize("early boot, radio off", early)
    if late:
        report += summarize("after Wi-Fi start", late)
    print("\n".join(report))

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["phase", "boot", "words_hex"])
        for i, s in enumerate(early):
            w.writerow(["early", i, " ".join(f"{x:08x}" for x in s)])
        for i, s in enumerate(late):
            w.writerow(["radio_on", i, " ".join(f"{x:08x}" for x in s)])
    print("saved", out)


if __name__ == "__main__":
    main()
