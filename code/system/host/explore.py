"""Bounded exhaustive exploration of the compiled authority and sensor code.

Every interleaving of gateway actions, including a reset at every crash opportunity inside a
request, is run against the real C code through the simulator (breadth first, so each
counterexample is a shortest one). The verdicts are then compared with the independently written
abstract model in ../../prototype/model.

Assumptions: tags cannot be forged (the attacker only handles genuine messages here; forgery and
corruption are covered by the fuzzer); the simulator's storage replaces the record atomically;
the cooldown is zero; at most 2 commands, 2 pieces of evidence, 2 challenges and 2 resets.
It is bounded testing of an implementation, not a proof.

Usage: python3 explore.py [--out folder]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import keys as keymod  # noqa: E402
from links import SimWorld  # noqa: E402
from protocol import ZERO_NONCE, Operator  # noqa: E402

MAX_COMMANDS = MAX_EVIDENCE = MAX_CHALLENGES = MAX_RESETS = 2
HIGH_VALUE, LOW_VALUE = 3000, 100
WINDOW_MS = 600000
PROPERTIES = ("once_command", "once_evidence", "current_state", "no_lost_command", "no_unreported_loss")
COMMITTED_STAGES = {6, 7}  # STAGE_COMMITTED, STAGE_ACT: recorded, pulse not yet started
MODEL = HERE.parent.parent / "prototype" / "model" / "model_results.json"


class Explorer:
    def __init__(self, keys: dict, arch: str, fresh: int, order: str, journal: int) -> None:
        self.arch, self.fresh, self.order, self.journal = arch, fresh, order, journal
        self.w = SimWorld(keys)
        self.op = Operator(keys, first_counter=0)
        for line in (f"mode {arch} {fresh}", f"order {order}", f"journal {journal}", "cooldown 0",
                     f"window {WINDOW_MS}"):
            self.w.authority.cmd(line)
        self.w.lib.simlib_set_phys(self.w.h, HIGH_VALUE)
        self.w.sleep(1.0)

    # A node is (simulator snapshot, harness bookkeeping). Bookkeeping is an immutable tuple:
    # phys_high, nonces issued, commands, evidences, actuations per command, uses per evidence, resets
    def start(self):
        return self.w.save(), (True, (), (), (), (), (), 0)

    def key(self, book):
        values, nonce = self.w.state()
        ram_cmd, ram_ev, st_cmd, st_ev, phase, valid, expired, ready = values
        high, nonces, cmds, evs, acted, used, resets = book
        chal = nonces.index(nonce) + 1 if valid and nonce in nonces else 0
        return (high, len(nonces), tuple(c[0] for c in cmds), tuple((e[0], e[1]) for e in evs), acted, used, resets,
                ram_cmd, ram_ev & 0xFFFFFFFF, st_cmd, st_ev & 0xFFFFFFFF, phase, chal, expired, ready)

    def authority(self, line: str) -> str:
        return self.w.lib.simlib_authority(self.w.h, line.encode()).decode()

    def successors(self, snap, book):
        """Yield (label, snapshot, bookkeeping, violated properties)."""
        high, nonces, cmds, evs, acted, used, resets = book
        lib, h = self.w.lib, self.w.h

        def fresh_copy():
            self.w.load(snap)

        if resets < MAX_RESETS:
            fresh_copy()
            self.w.authority.restart()
            yield "reset", self.w.save(), (high, nonces, cmds, evs, acted, used, resets + 1), []

        fresh_copy()
        lib.simlib_set_phys(h, LOW_VALUE if high else HIGH_VALUE)
        yield "physical value changes", self.w.save(), (not high, nonces, cmds, evs, acted, used, resets), []

        if self.fresh == 3:
            if len(nonces) < MAX_CHALLENGES:
                fresh_copy()
                nonce = self.authority("chal").split(",")[1].split()[0]
                yield "gateway requests a challenge", self.w.save(), (high, nonces + (nonce,), cmds, evs, acted, used,
                                                                      resets), []
            fresh_copy()
            values, _ = self.w.state()
            if values[5] and not values[6]:
                self.w.sleep(WINDOW_MS / 1000 + 1)
                yield "challenge window expires", self.w.save(), book, []

        if len(cmds) < MAX_COMMANDS:
            fresh_copy()
            values, current = self.w.state()
            use = current if self.fresh == 3 and values[5] and current in nonces else ZERO_NONCE
            self.op.counter = len(cmds)
            body, tag = self.op.command(use, 50, 2000, 4095)
            index = nonces.index(use) + 1 if use in nonces else 0
            yield "operator issues a command", snap, (high, nonces, cmds + ((index, body, tag),), evs, acted + (0,),
                                                      used, resets), []

        if self.arch == "C" and len(evs) < MAX_EVIDENCE:
            for nonce in (nonces if self.fresh == 3 else (ZERO_NONCE,)):
                fresh_copy()
                line = lib.simlib_sensor(h, f"read {nonce}".encode()).decode()
                _, body, tag, _ = line.split("\n")[0].split(",")
                index = nonces.index(nonce) + 1 if nonce in nonces else 0
                yield (f"sensor signs evidence ({'high' if high else 'low'})", self.w.save(),
                       (high, nonces, cmds, evs + ((index, high, body, tag),), acted, used + (0,), resets), [])

        for ci, (_, body, tag) in enumerate(cmds):
            if self.arch == "A":
                options = [(None, f"req {body} {tag} {HIGH_VALUE}", "value claimed high by gateway")]
            elif self.arch == "B":
                options = [(None, f"req {body} {tag}", "own sensor")]
            else:
                options = [(ei, f"req {body} {tag} {e[2]} {e[3]}", f"evidence {ei + 1}") for ei, e in enumerate(evs)]
            for ei, line, what in options:
                yield from self.deliver(snap, book, ci, ei, line, what)

    def deliver(self, snap, book, ci, ei, line, what):
        high, nonces, cmds, evs, acted, used, resets = book
        lib, h = self.w.lib, self.w.h
        points = [None] + (list(range(32)) if resets < MAX_RESETS else [])
        for k in points:
            self.w.load(snap)
            self.w.sensor.cmd("obs")
            lib.simlib_set_crash(h, -1 if k is None else k)
            reply = self.authority(line)
            crashed = bool(lib.simlib_crashed(h))
            lib.simlib_set_crash(h, -1)
            if k is not None and not crashed:
                break  # past the last crash opportunity
            pulsed = int(self.w.sensor.cmd("obs")[0].split(",")[2])
            if not crashed:
                self.w.sleep(0.06)  # the pulse ends
            values, _ = self.w.state()
            a, u, bad = list(acted), list(used), []
            label = f"deliver command {ci + 1} with {what}"
            label += "" if k is None else f", reset at point {k}"
            if pulsed:
                a[ci] = min(a[ci] + 1, 2)
                if a[ci] > 1:
                    bad.append("once_command")
                if ei is not None:
                    u[ei] = min(u[ei] + 1, 2)
                    if u[ei] > 1:
                        bad.append("once_evidence")
                if not high:
                    bad.append("current_state")  # the decision to act came while the value was out of range
                label += "; actuates"
            elif crashed:
                stage = self.crash_stage()
                counter = ci + 1
                stored = values[2] == counter
                # A command that already ran once cannot be "lost" by a reset during a later resend.
                consumed = acted[ci] == 0 and self.fresh != 0 and self.order == "before" and (
                    stage in COMMITTED_STAGES or ((self.fresh == 2 or self.journal) and stored))
                if consumed:
                    bad.append("no_lost_command")
                    if not (self.journal and stored and values[4] == 3):
                        bad.append("no_unreported_loss")
            elif "RES,ACCEPT" in reply:
                raise AssertionError(f"accepted without a pulse: {label}")
            yield (label, self.w.save(), (high, nonces, cmds, evs, tuple(a), tuple(u), resets + int(crashed)), bad)

    def crash_stage(self) -> int:
        return self.w.lib.simlib_crash_stage(self.w.h)

    def explore(self) -> dict:
        snap, book = self.start()
        self.w.load(snap)
        root = self.key(book)
        parent = {root: None}
        queue = deque([(snap, book, root)])
        found: dict[str, list[str]] = {}
        transitions = 0

        def trace(k):
            out = []
            while parent[k] is not None:
                k, label = parent[k]
                out.append(label)
            return out[::-1]

        while queue:
            snap, book, here = queue.popleft()
            for label, s2, b2, bad in self.successors(snap, book):
                transitions += 1
                self.w.load(s2)
                k2 = self.key(b2)
                for p in bad:
                    if p not in found:
                        found[p] = trace(here) + [label]
                if k2 not in parent:
                    parent[k2] = (here, label)
                    queue.append((s2, b2, k2))
        self.w.close()
        return {"arch": self.arch, "fresh": self.fresh, "order": self.order, "journal": self.journal,
                "states": len(parent), "transitions": transitions, "violations": found}


def applicable(prop: str, arch: str, journal: int) -> bool:
    return not (prop == "once_evidence" and arch != "C") and not (prop == "no_unreported_loss" and not journal)


def compare(results: list[dict]) -> tuple[list[str], int]:
    """Differences from the abstract model on the four properties both define (journal off)."""
    model = {(r["arch"], r["fresh"], r["order"]): r for r in json.loads(MODEL.read_text())["results"]}
    differences, compared = [], 0
    for r in results:
        if r["journal"]:
            continue
        m = model[(r["arch"], r["fresh"], r["order"])]
        for p in PROPERTIES[:4]:
            if not applicable(p, r["arch"], 0):
                continue
            compared += 1
            if (p in r["violations"]) != (p in m["violations"]):
                differences.append(f"{r['arch']} F{r['fresh']} {r['order']}: {p}: code "
                                   f"{'violated' if p in r['violations'] else 'holds'}, model "
                                   f"{'violated' if p in m['violations'] else 'holds'}")
    return differences, compared


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE.parent / "results" / "exploration"))
    args = ap.parse_args()
    keys = {k: bytes.fromhex(v) for k, v in keymod.new_keys().items()}
    results = []
    for journal in (0, 1):
        for arch in "ABC":
            for fresh in range(4):
                for order in ("before", "after"):
                    r = Explorer(keys, arch, fresh, order, journal).explore()
                    results.append(r)
                    print(f"{arch} F{fresh} {order:6} journal={journal}: {r['states']} states, "
                          f"{r['transitions']} transitions, violated: {sorted(r['violations']) or 'none'}", flush=True)
    differences, compared = compare(results)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    bounds = {"commands": MAX_COMMANDS, "evidence": MAX_EVIDENCE, "challenges": MAX_CHALLENGES, "resets": MAX_RESETS}
    (out / "exploration.json").write_text(json.dumps(
        {"bounds": bounds, "results": results, "model_comparison": {"compared": compared,
                                                                    "differences": differences}}, indent=1))
    L = ["# Exhaustive exploration of the compiled firmware logic", "", f"Bounds: {bounds}.",
         "'holds' means no violation found within these bounds.", "",
         "| Arch | F | Commit | Journal | States | Transitions | " + " | ".join(PROPERTIES) + " |",
         "|" + "---|" * 11]
    for r in results:
        cells = ["n/a" if not applicable(p, r["arch"], r["journal"]) else
                 f"violated ({len(r['violations'][p])})" if p in r["violations"] else "holds" for p in PROPERTIES]
        L.append(f"| {r['arch']} | {r['fresh']} | {r['order']} act | {r['journal']} | {r['states']} | "
                 f"{r['transitions']} | " + " | ".join(cells) + " |")
    L += ["", "## Comparison with the abstract model", "",
          f"{compared - len(differences)} of {compared} verdicts agree."] + [f"- {d}" for d in differences]
    L += ["", "## Shortest counterexamples (design C, journal off)", ""]
    for r in results:
        if r["arch"] == "C" and not r["journal"]:
            L += [f"- F{r['fresh']}, commit {r['order']} act, **{p}**: " + " -> ".join(t)
                  for p, t in r["violations"].items()]
    (out / "exploration.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"model comparison: {compared - len(differences)}/{compared} agree")
    for d in differences:
        print(" ", d)


if __name__ == "__main__":
    main()
