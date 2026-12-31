"""The delay limit of each fitted model: the smallest lateness that is vetoed on that ground alone.

    python3 delay_bound.py            (needs build-host/lib/libsim.so; run in WSL)

Any accepted request has a lateness below this value (SPEC_ML.md, amendment 7). The surprisal is
computed by the compiled firmware function, so the figures are the firmware's own.
"""
from __future__ import annotations

import ctypes
import json
from pathlib import Path

from common import CONTEXTS, FEATURES, Model, context_name

HERE = Path(__file__).resolve().parent
LIBRARY = HERE.parent / "build-host" / "lib" / "libsim.so"
REPEATS = range(5, 10)
HIGHEST = 1 << 22  # ms; far beyond any delay of interest, and exact in single precision


def limit(surprisal, model: Model, feature: str) -> int | None:
    j = FEATURES.index(feature)
    value = lambda u: surprisal(ctypes.byref(model), j, float(u))  # noqa: E731
    if value(HIGHEST) <= model.tau:
        return None
    lo, hi = 0, HIGHEST
    while lo < hi:
        mid = (lo + hi) // 2
        if value(mid) > model.tau:
            hi = mid
        else:
            lo = mid + 1
    assert value(lo) > model.tau and (lo == 0 or value(lo - 1) <= model.tau)
    return lo


def main() -> None:
    lib = ctypes.CDLL(str(LIBRARY))
    lib.screen_surprisal.restype = ctypes.c_float
    lib.screen_surprisal.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_float]
    out = {}
    for arch, fresh in CONTEXTS:
        ctx = context_name(arch, fresh)
        for k in REPEATS:
            m = Model.from_buffer_copy((HERE / "models" / f"{ctx}_{k}.bin").read_bytes())
            row = {"tau": m.tau}
            for feature in ("cmd_late",) + (("ev_late",) if arch == "C" else ()):
                j = FEATURES.index(feature)
                assert not m.name_only & (1 << j), "the limit needs the feature to count toward the score"
                table = m.upper[j]
                assert all(table.s[i] <= table.s[i + 1] for i in range(table.n - 1)), "surprisal must not fall"
                row[feature] = limit(lib.screen_surprisal, m, feature)
                # whether the threshold lies above every tabulated step, so that only the tail makes the limit finite
                row[f"{feature}_needs_tail"] = bool(table.s[table.n - 1] <= m.tau)
            out[f"{ctx}_{k}"] = row
            print(ctx, k, row, flush=True)
    (HERE / "results" / "delay_bound.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
