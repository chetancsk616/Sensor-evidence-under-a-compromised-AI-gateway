"""Names shared by the data generator, the trainer and the tests of the screen."""
from __future__ import annotations

import ctypes
import math
import sys
from pathlib import Path

ML = Path(__file__).resolve().parent
SYSTEM = ML.parent
sys.path.insert(0, str(SYSTEM / "host"))

FEATURES = ("cmd_late", "ev_late", "chal_age", "chals", "bad_recent", "dup_cmd", "rate", "young", "ev_gap",
            "ev_back", "lead", "value_jump", "pulse_ms")
N_UP = 11  # the first eleven are suspicious only when high
# These describe what happened before a request; they name threats but never veto (SPEC_ML.md, amendment 4).
NAME_ONLY = ("chals", "bad_recent", "rate", "young", "ev_gap", "value_jump")
CLASSES = ("benign", "replay", "delay", "stale_evidence", "evidence_reuse", "forgery", "flood", "reset_replay",
           "burst")
REASONS = ("OK", "BAD_FORM", "BAD_CMD_TAG", "BAD_CMD_FIELDS", "WRONG_DEVICE", "NO_CHAL", "CHAL_EXPIRED",
           "STALE_CMD", "BAD_VALUE", "SENSOR_FAIL", "BAD_EV_TAG", "BAD_EV_FIELDS", "WRONG_NODE", "STALE_EV",
           "CONDITION", "OVER_LIMIT", "RATE", "STORE_FAIL", "ACT_FAIL", "NOT_READY", "SCREENED", "NO_BOUND", "MARGIN",
           "TOO_OLD", "BOUND_VIOLATED")
BINS, N_FEATURES, N_CLASSES, N_REASONS = 64, 13, 9, 24
STUDY_REASONS = 21  # reason codes that existed in the detector study; the age guard added later ones
N_INPUTS = N_FEATURES + 2 + N_REASONS
CONTEXTS = (("C", 0), ("C", 2), ("C", 3), ("B", 2))
THRESHOLD = 2000  # the commanded condition: value >= THRESHOLD


class Steps(ctypes.Structure):
    _fields_ = [("n", ctypes.c_uint32), ("at", ctypes.c_float * BINS), ("s", ctypes.c_float * BINS)]


class Model(ctypes.Structure):
    """Mirrors screen_model_t; its size is checked against the compiled code before use."""
    _fields_ = [("upper", Steps * N_FEATURES), ("lower", Steps * N_FEATURES),
                ("tail_beta", ctypes.c_float * N_FEATURES), ("two_sided", ctypes.c_uint32),
                ("name_only", ctypes.c_uint32),
                ("top_k", ctypes.c_uint32), ("tau", ctypes.c_float),
                ("weight", (ctypes.c_float * N_INPUTS) * N_CLASSES), ("bias", ctypes.c_float * N_CLASSES),
                ("mask", ctypes.c_uint32 * N_REASONS)]


def context_name(arch: str, fresh: int) -> str:
    return f"{arch}F{fresh}"


def surprisal_label(x: float) -> str:
    return "inf" if math.isinf(x) else f"{x:.3f}"
