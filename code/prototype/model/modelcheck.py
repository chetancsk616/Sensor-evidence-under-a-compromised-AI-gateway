"""Bounded exhaustive exploration of the authority's accept / commit / actuate / reset logic.

Every interleaving of attacker actions is explored (breadth first, so each counterexample is a
shortest one) for each architecture x freshness variant x commit order, within small bounds.

Assumptions (state them with any result): MACs are unforgeable; challenges are unpredictable and
never repeat; one NVS commit is atomic; the authority handles one request at a time; time is
abstract (a challenge can expire at any moment); the rate limit is ignored; the model is hand
written and is not derived from the C code. It is bounded checking, not a proof.

Usage: python modelcheck.py  (writes model_results.md and model_results.json)
"""
from __future__ import annotations

import json
from collections import deque
from pathlib import Path
from typing import Iterator, NamedTuple

MAX_COMMANDS = 2
MAX_EVIDENCE = 2
MAX_CHALLENGES = 2
MAX_RESETS = 2

PROPERTIES = {
    "once_command": "one operator command causes at most one actuation",
    "once_evidence": "one piece of signed evidence supports at most one actuation",
    "current_state": "when the authority decides to act, the physical value really is in range",
    "no_lost_command": "a reset never consumes a command without executing it",
}


class State(NamedTuple):
    ram: tuple          # F1 counters (command, evidence)
    nv: tuple           # F2 counters
    chal: tuple | None  # F3 (id, still within window)
    nchal: int          # challenges issued so far
    cmds: tuple         # nonce of each operator command; its counter is index + 1
    evs: tuple          # (nonce, value_high) of each evidence; its counter is index + 1
    acted: tuple        # actuations per command
    used: tuple         # actuations per evidence
    phys: bool          # physical value in range?
    pend: tuple | None  # (command, evidence or None, truthful, remaining steps, committed, acted)
    resets: int


INITIAL = State((0, 0), (0, 0), None, 0, (), (), (), (), True, None, 0)


def successors(s: State, arch: str, fresh: int, order: str) -> Iterator[tuple[str, State, str | None]]:
    """Yield (action label, next state, violated property or None)."""
    if s.resets < MAX_RESETS:
        lost = s.pend is not None and s.pend[4] and not s.pend[5] and fresh != 0
        yield "reset", s._replace(ram=(0, 0), chal=None, pend=None, resets=s.resets + 1), \
            "no_lost_command" if lost else None

    if s.pend is not None:      # busy: the only other thing that can happen is the next step
        ci, ei, truthful, steps, committed, acted = s.pend
        step, rest = steps[0], steps[1:]
        t, bad = s, None
        if step == "commit":
            counters = (ci + 1, 0 if ei is None else ei + 1)
            if fresh == 1:
                t = t._replace(ram=counters)
            elif fresh == 2:
                t = t._replace(nv=counters)
            elif fresh == 3:
                t = t._replace(chal=None)
            committed = True
        else:
            counts = list(t.acted)
            counts[ci] = min(counts[ci] + 1, 2)
            t = t._replace(acted=tuple(counts))
            if counts[ci] > 1:
                bad = "once_command"
            if ei is not None:
                uses = list(t.used)
                uses[ei] = min(uses[ei] + 1, 2)
                t = t._replace(used=tuple(uses))
                if uses[ei] > 1:
                    yield "actuate", t._replace(pend=(ci, ei, truthful, rest, committed, True) if rest else None), \
                        "once_evidence"
            if not truthful:
                yield "actuate", t._replace(pend=(ci, ei, truthful, rest, committed, True) if rest else None), \
                    "current_state"
            acted = True
        t = t._replace(pend=(ci, ei, truthful, rest, committed, acted) if rest else None)
        yield ("actuate" if step == "act" else "commit counter/challenge"), t, bad
        return

    yield "physical value changes", s._replace(phys=not s.phys), None
    if fresh == 3:
        if s.nchal < MAX_CHALLENGES:
            yield "gateway requests a challenge", s._replace(chal=(s.nchal + 1, True), nchal=s.nchal + 1), None
        if s.chal and s.chal[1]:
            yield "challenge window expires", s._replace(chal=(s.chal[0], False)), None
    if len(s.cmds) < MAX_COMMANDS:
        nonce = s.chal[0] if fresh == 3 and s.chal else 0
        yield "operator issues a command", s._replace(cmds=s.cmds + (nonce,), acted=s.acted + (0,)), None
    if arch == "C" and len(s.evs) < MAX_EVIDENCE:
        nonces = range(1, s.nchal + 1) if fresh == 3 else (0,)
        for n in nonces:
            yield f"sensor signs evidence ({'high' if s.phys else 'low'})", \
                s._replace(evs=s.evs + ((n, s.phys),), used=s.used + (0,)), None

    def is_fresh(ctr: int, nonce: int, slot: int) -> bool:
        if fresh == 1:
            return ctr > s.ram[slot]
        if fresh == 2:
            return ctr > s.nv[slot]
        if fresh == 3:
            return s.chal is not None and s.chal[1] and nonce == s.chal[0]
        return True

    steps = ("commit", "act") if order == "before" else ("act", "commit")
    for ci, cnonce in enumerate(s.cmds):
        if not is_fresh(ci + 1, cnonce, 0):
            continue
        if arch == "A":       # the gateway may claim any value, so it always claims "high"
            options = [(None, True, "value claimed high by gateway")]
        elif arch == "B":
            options = [(None, s.phys, "own sensor")]
        else:
            options = [(ei, high, f"evidence {ei + 1}") for ei, (n, high) in enumerate(s.evs)
                       if is_fresh(ei + 1, n, 1)]
        for ei, high, label in options:
            if high:
                yield f"deliver command {ci + 1} with {label}; accepted", \
                    s._replace(pend=(ci, ei, s.phys, steps, False, False)), None


def explore(arch: str, fresh: int, order: str) -> dict:
    parent: dict[State, tuple[State, str] | None] = {INITIAL: None}
    queue = deque([INITIAL])
    found: dict[str, list[str]] = {}

    def trace(state: State) -> list[str]:
        out = []
        while parent[state] is not None:
            state, label = parent[state]
            out.append(label)
        return out[::-1]

    while queue:
        s = queue.popleft()
        for label, t, bad in successors(s, arch, fresh, order):
            if bad and bad not in found:
                found[bad] = trace(s) + [label]
            if t not in parent:
                parent[t] = (s, label)
                queue.append(t)
    return {"arch": arch, "fresh": fresh, "order": order, "states": len(parent), "violations": found}


def main() -> None:
    results = [explore(a, f, o) for a in "ABC" for f in range(4) for o in ("before", "after")]
    here = Path(__file__).resolve().parent
    bounds = {"commands": MAX_COMMANDS, "evidence": MAX_EVIDENCE, "challenges": MAX_CHALLENGES, "resets": MAX_RESETS}
    (here / "model_results.json").write_text(json.dumps({"bounds": bounds, "results": results}, indent=1))
    L = ["# Model-checking results", "", f"Bounds: {bounds}. 'holds' means no violation within these bounds.", ""]
    L += [f"- **{k}**: {v}" for k, v in PROPERTIES.items()]
    L += ["", "| Arch | F | Commit order | States | " + " | ".join(PROPERTIES) + " |", "|---|---|---|---|" + "---|" * 4]
    for r in results:
        cells = []
        for p in PROPERTIES:
            if p == "once_evidence" and r["arch"] != "C":
                cells.append("n/a")
            else:
                cells.append(f"violated ({len(r['violations'][p])} steps)" if p in r["violations"] else "holds")
        L.append(f"| {r['arch']} | {r['fresh']} | {r['order']} act | {r['states']} | " + " | ".join(cells) + " |")
    L += ["", "## Shortest counterexamples (architecture C)", ""]
    for r in results:
        if r["arch"] != "C":
            continue
        for p, t in r["violations"].items():
            L.append(f"- F{r['fresh']}, commit {r['order']} act, **{p}**: " + " -> ".join(t))
    (here / "model_results.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
