# Exhaustive exploration of the compiled firmware logic

Bounds: {'commands': 2, 'evidence': 2, 'challenges': 2, 'resets': 2}.
'holds' means no violation found within these bounds.

| Arch | F | Commit | Journal | States | Transitions | once_command | once_evidence | current_state | no_lost_command | no_unreported_loss |
|---|---|---|---|---|---|---|---|---|---|---|
| A | 0 | before act | 0 | 78 | 1204 | violated (3) | n/a | violated (3) | holds | n/a |
| A | 0 | after act | 0 | 78 | 1204 | violated (3) | n/a | violated (3) | holds | n/a |
| A | 1 | before act | 0 | 106 | 808 | violated (3) | n/a | violated (3) | violated (2) | n/a |
| A | 1 | after act | 0 | 106 | 808 | violated (3) | n/a | violated (3) | holds | n/a |
| A | 2 | before act | 0 | 58 | 474 | holds | n/a | violated (3) | violated (2) | n/a |
| A | 2 | after act | 0 | 92 | 748 | violated (3) | n/a | violated (3) | holds | n/a |
| A | 3 | before act | 0 | 462 | 2782 | holds | n/a | violated (4) | violated (3) | n/a |
| A | 3 | after act | 0 | 462 | 2782 | holds | n/a | violated (4) | holds | n/a |
| B | 0 | before act | 0 | 78 | 868 | violated (3) | n/a | holds | holds | n/a |
| B | 0 | after act | 0 | 78 | 868 | violated (3) | n/a | holds | holds | n/a |
| B | 1 | before act | 0 | 106 | 664 | violated (3) | n/a | holds | violated (2) | n/a |
| B | 1 | after act | 0 | 106 | 664 | violated (3) | n/a | holds | holds | n/a |
| B | 2 | before act | 0 | 58 | 384 | holds | n/a | holds | violated (2) | n/a |
| B | 2 | after act | 0 | 92 | 598 | violated (3) | n/a | holds | holds | n/a |
| B | 3 | before act | 0 | 462 | 2622 | holds | n/a | holds | violated (3) | n/a |
| B | 3 | after act | 0 | 462 | 2622 | holds | n/a | holds | holds | n/a |
| C | 0 | before act | 0 | 558 | 13180 | violated (4) | violated (4) | violated (4) | holds | n/a |
| C | 0 | after act | 0 | 558 | 13180 | violated (4) | violated (4) | violated (4) | holds | n/a |
| C | 1 | before act | 0 | 618 | 5494 | violated (4) | violated (4) | violated (4) | violated (3) | n/a |
| C | 1 | after act | 0 | 618 | 5494 | violated (4) | violated (4) | violated (4) | holds | n/a |
| C | 2 | before act | 0 | 286 | 2734 | holds | holds | violated (4) | violated (3) | n/a |
| C | 2 | after act | 0 | 580 | 5432 | violated (4) | violated (4) | violated (4) | holds | n/a |
| C | 3 | before act | 0 | 5566 | 43956 | holds | holds | violated (5) | violated (4) | n/a |
| C | 3 | after act | 0 | 5566 | 43956 | holds | holds | violated (5) | holds | n/a |
| A | 0 | before act | 1 | 186 | 3184 | violated (3) | n/a | violated (3) | holds | holds |
| A | 0 | after act | 1 | 178 | 2944 | violated (3) | n/a | violated (3) | holds | holds |
| A | 1 | before act | 1 | 162 | 1428 | violated (3) | n/a | violated (3) | violated (2) | holds |
| A | 1 | after act | 1 | 168 | 1446 | violated (3) | n/a | violated (3) | holds | holds |
| A | 2 | before act | 1 | 74 | 568 | holds | n/a | violated (3) | violated (2) | holds |
| A | 2 | after act | 1 | 120 | 878 | violated (3) | n/a | violated (3) | holds | holds |
| A | 3 | before act | 1 | 678 | 3918 | holds | n/a | violated (4) | violated (3) | holds |
| A | 3 | after act | 1 | 682 | 3930 | holds | n/a | violated (4) | holds | holds |
| B | 0 | before act | 1 | 186 | 2214 | violated (3) | n/a | holds | holds | holds |
| B | 0 | after act | 1 | 178 | 2054 | violated (3) | n/a | holds | holds | holds |
| B | 1 | before act | 1 | 162 | 1108 | violated (3) | n/a | holds | violated (2) | holds |
| B | 1 | after act | 1 | 168 | 1126 | violated (3) | n/a | holds | holds | holds |
| B | 2 | before act | 1 | 74 | 468 | holds | n/a | holds | violated (2) | holds |
| B | 2 | after act | 1 | 120 | 718 | violated (3) | n/a | holds | holds | holds |
| B | 3 | before act | 1 | 678 | 3698 | holds | n/a | holds | violated (3) | holds |
| B | 3 | after act | 1 | 682 | 3710 | holds | n/a | holds | holds | holds |
| C | 0 | before act | 1 | 1814 | 52120 | violated (4) | violated (4) | violated (4) | holds | holds |
| C | 0 | after act | 1 | 1574 | 44038 | violated (4) | violated (4) | violated (4) | holds | holds |
| C | 1 | before act | 1 | 902 | 9340 | violated (4) | violated (4) | violated (4) | violated (3) | holds |
| C | 1 | after act | 1 | 912 | 9380 | violated (4) | violated (4) | violated (4) | holds | holds |
| C | 2 | before act | 1 | 350 | 3198 | holds | holds | violated (4) | violated (3) | holds |
| C | 2 | after act | 1 | 720 | 6254 | violated (4) | violated (4) | violated (4) | holds | holds |
| C | 3 | before act | 1 | 7046 | 55152 | holds | holds | violated (5) | violated (4) | holds |
| C | 3 | after act | 1 | 7050 | 55172 | holds | holds | violated (5) | holds | holds |

## Comparison with the abstract model

80 of 80 verdicts agree.

## Shortest counterexamples (design C, journal off)

- F0, commit before act, **current_state**: operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; actuates
- F0, commit before act, **once_command**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; actuates -> deliver command 1 with evidence 1; actuates
- F0, commit before act, **once_evidence**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; actuates -> deliver command 1 with evidence 1; actuates
- F0, commit after act, **current_state**: operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; actuates
- F0, commit after act, **once_command**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; actuates -> deliver command 1 with evidence 1; actuates
- F0, commit after act, **once_evidence**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1; actuates -> deliver command 1 with evidence 1; actuates
- F1, commit before act, **no_lost_command**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1, reset at point 5
- F1, commit before act, **no_unreported_loss**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1, reset at point 5
- F1, commit before act, **current_state**: operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; actuates
- F1, commit before act, **once_command**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1, reset at point 8; actuates -> deliver command 1 with evidence 1; actuates
- F1, commit before act, **once_evidence**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1, reset at point 8; actuates -> deliver command 1 with evidence 1; actuates
- F1, commit after act, **current_state**: operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; actuates
- F1, commit after act, **once_command**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1, reset at point 6; actuates -> deliver command 1 with evidence 1; actuates
- F1, commit after act, **once_evidence**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1, reset at point 6; actuates -> deliver command 1 with evidence 1; actuates
- F2, commit before act, **no_lost_command**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1, reset at point 6
- F2, commit before act, **no_unreported_loss**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1, reset at point 6
- F2, commit before act, **current_state**: operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; actuates
- F2, commit after act, **current_state**: operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; actuates
- F2, commit after act, **once_command**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1, reset at point 6; actuates -> deliver command 1 with evidence 1; actuates
- F2, commit after act, **once_evidence**: operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1, reset at point 6; actuates -> deliver command 1 with evidence 1; actuates
- F3, commit before act, **no_lost_command**: gateway requests a challenge -> operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1, reset at point 5
- F3, commit before act, **no_unreported_loss**: gateway requests a challenge -> operator issues a command -> sensor signs evidence (high) -> deliver command 1 with evidence 1, reset at point 5
- F3, commit before act, **current_state**: gateway requests a challenge -> operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; actuates
- F3, commit after act, **current_state**: gateway requests a challenge -> operator issues a command -> sensor signs evidence (high) -> physical value changes -> deliver command 1 with evidence 1; actuates
