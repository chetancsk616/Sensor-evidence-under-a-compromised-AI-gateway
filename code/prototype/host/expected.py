"""Pre-registered expectations (see ../SPEC.md). True means a pulse is expected."""
from __future__ import annotations

ARCHS = ("A", "B", "C")
FRESH = (0, 1, 2, 3)
TESTS = ("legit", "false_value", "tamper_cmd", "forge_cmd", "over_limit", "rate", "replay_now",
         "replay_swreset", "replay_hwreset", "reuse_evidence", "reuse_evidence_reset", "withheld_500ms", "withheld_3s",
         "legit_after_reset", "sensor_reboot")


def cells() -> list[tuple[str, str, int]]:
    return [(t, a, f) for t in TESTS for a in ARCHS for f in FRESH if not (t == "sensor_reboot" and a != "C")]


def expected(test: str, arch: str, f: int) -> bool:
    if test in ("legit", "legit_after_reset", "sensor_reboot"):
        return True
    if test == "false_value":
        return arch == "A"
    if test in ("tamper_cmd", "forge_cmd", "over_limit", "rate"):
        return False
    if test == "replay_now":
        return f == 0
    if test in ("replay_swreset", "replay_hwreset"):
        return f in (0, 1)
    if test == "reuse_evidence":
        return arch == "A" or (arch == "C" and f == 0)
    if test == "reuse_evidence_reset":
        return arch == "A" or (arch == "C" and f in (0, 1))
    if test == "withheld_500ms":
        return arch != "B"
    if test == "withheld_3s":
        return arch != "B" and f != 3
    raise ValueError(test)


# Reset race: the largest number of pulses one command may produce.
RACE_MAX = {1: 2, 2: 1, 3: 1}
