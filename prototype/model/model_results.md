# Model-checking results

Bounds: {'commands': 2, 'evidence': 2, 'challenges': 2, 'resets': 2}. 'holds' means no violation within these bounds.

- **once_command**: one operator command causes at most one actuation
- **once_evidence**: one piece of signed evidence supports at most one actuation
- **current_state**: when the authority decides to act, the physical value really is in range
- **no_lost_command**: a reset never consumes a command without executing it

| Arch | F | Commit order | States | once_command | once_evidence | current_state | no_lost_command |
|---|---|---|---|---|---|---|---|
| A | 0 | before act | 330 | violated (7 steps) | n/a | violated (5 steps) | holds |
| A | 0 | after act | 288 | violated (6 steps) | n/a | violated (4 steps) | holds |
| A | 1 | before act | 270 | violated (8 steps) | n/a | violated (5 steps) | violated (4 steps) |
| A | 1 | after act | 268 | violated (6 steps) | n/a | violated (4 steps) | holds |
| A | 2 | before act | 110 | holds | n/a | violated (5 steps) | violated (4 steps) |
| A | 2 | after act | 224 | violated (6 steps) | n/a | violated (4 steps) | holds |
| A | 3 | before act | 582 | holds | n/a | violated (6 steps) | violated (5 steps) |
| A | 3 | after act | 582 | holds | n/a | violated (5 steps) | holds |
| B | 0 | before act | 204 | violated (7 steps) | n/a | holds | holds |
| B | 0 | after act | 183 | violated (6 steps) | n/a | holds | holds |
| B | 1 | before act | 188 | violated (8 steps) | n/a | holds | violated (4 steps) |
| B | 1 | after act | 187 | violated (6 steps) | n/a | holds | holds |
| B | 2 | before act | 84 | holds | n/a | holds | violated (4 steps) |
| B | 2 | after act | 158 | violated (6 steps) | n/a | holds | holds |
| B | 3 | before act | 522 | holds | n/a | holds | violated (5 steps) |
| B | 3 | after act | 522 | holds | n/a | holds | holds |
| C | 0 | before act | 3210 | violated (8 steps) | violated (8 steps) | violated (6 steps) | holds |
| C | 0 | after act | 2688 | violated (7 steps) | violated (7 steps) | violated (5 steps) | holds |
| C | 1 | before act | 1494 | violated (9 steps) | violated (9 steps) | violated (6 steps) | violated (5 steps) |
| C | 1 | after act | 1460 | violated (7 steps) | violated (7 steps) | violated (5 steps) | holds |
| C | 2 | before act | 482 | holds | holds | violated (6 steps) | violated (5 steps) |
| C | 2 | after act | 1332 | violated (7 steps) | violated (7 steps) | violated (5 steps) | holds |
| C | 3 | before act | 6358 | holds | holds | violated (7 steps) | violated (6 steps) |
| C | 3 | after act | 6358 | holds | holds | violated (6 steps) | holds |

## Shortest counterexamples (architecture C)

- F0, commit before act, **current_state**: operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; accepted -> commit counter/challenge -> actuate
- F0, commit before act, **once_evidence**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; accepted -> commit counter/challenge -> actuate -> deliver command 1 with evidence 1; accepted -> commit counter/challenge -> actuate
- F0, commit before act, **once_command**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; accepted -> commit counter/challenge -> actuate -> deliver command 1 with evidence 1; accepted -> commit counter/challenge -> actuate
- F0, commit after act, **current_state**: operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; accepted -> actuate
- F0, commit after act, **once_evidence**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; accepted -> actuate -> reset -> deliver command 1 with evidence 1; accepted -> actuate
- F0, commit after act, **once_command**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; accepted -> actuate -> reset -> deliver command 1 with evidence 1; accepted -> actuate
- F1, commit before act, **no_lost_command**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; accepted -> commit counter/challenge -> reset
- F1, commit before act, **current_state**: operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; accepted -> commit counter/challenge -> actuate
- F1, commit before act, **once_evidence**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; accepted -> commit counter/challenge -> actuate -> reset -> deliver command 1 with evidence 1; accepted -> commit counter/challenge -> actuate
- F1, commit before act, **once_command**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; accepted -> commit counter/challenge -> actuate -> reset -> deliver command 1 with evidence 1; accepted -> commit counter/challenge -> actuate
- F1, commit after act, **current_state**: operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; accepted -> actuate
- F1, commit after act, **once_evidence**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; accepted -> actuate -> reset -> deliver command 1 with evidence 1; accepted -> actuate
- F1, commit after act, **once_command**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; accepted -> actuate -> reset -> deliver command 1 with evidence 1; accepted -> actuate
- F2, commit before act, **no_lost_command**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; accepted -> commit counter/challenge -> reset
- F2, commit before act, **current_state**: operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; accepted -> commit counter/challenge -> actuate
- F2, commit after act, **current_state**: operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; accepted -> actuate
- F2, commit after act, **once_evidence**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; accepted -> actuate -> reset -> deliver command 1 with evidence 1; accepted -> actuate
- F2, commit after act, **once_command**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; accepted -> actuate -> reset -> deliver command 1 with evidence 1; accepted -> actuate
- F3, commit before act, **no_lost_command**: gateway requests a challenge -> operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; accepted -> commit counter/challenge -> reset
- F3, commit before act, **current_state**: gateway requests a challenge -> operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; accepted -> commit counter/challenge -> actuate
- F3, commit after act, **current_state**: gateway requests a challenge -> operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; accepted -> actuate
