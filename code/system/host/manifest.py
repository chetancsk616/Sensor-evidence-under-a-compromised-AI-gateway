"""Record exactly which code produced a run."""
from __future__ import annotations

import hashlib
import platform
from datetime import datetime
from pathlib import Path

SYSTEM = Path(__file__).resolve().parent.parent
PATTERNS = ("SPEC.md", "components/*/src/*.c", "components/*/include/*.h", "firmware/*/main/main.c",
            "firmware/*/sdkconfig.defaults", "firmware/*/build/sys_*.bin", "host/*.py")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_manifest(args, seed: int, rig, extra: list[Path]) -> dict:
    files = sorted({p for pattern in PATTERNS for p in SYSTEM.glob(pattern)} | set(extra))
    return {
        "started": datetime.now().astimezone().isoformat(timespec="seconds"),
        "simulated": args.sim,
        "seed": seed,
        "args": vars(args),
        "host": {"python": platform.python_version(), "system": platform.platform()},
        "sha256": {p.relative_to(SYSTEM).as_posix(): sha256(p) for p in files if p.is_file()},
        "authority": rig.auth.cmd("info") + rig.auth.cmd("sys"),
        "sensor": rig.sens.cmd("sys"),
    }
