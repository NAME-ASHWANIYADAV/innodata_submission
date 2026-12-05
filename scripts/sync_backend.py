"""Sync the Python the cloud backend serves from, out of this repository.

`deploy/innoforge_backend/` vendors a copy of the `gauntlet` package plus
`verify_claims.py`, because Render deploys that directory as a standalone
repository. Nothing kept the copy up to date, so it had already drifted: the
backend was serving an older `gauntlet/console/api.py` than the console.

This script makes the root the single source of truth. Its own entry point
(`deploy/innoforge_backend/server.py`) is NOT touched - that file is
deliberately different (CORS, read-only, keep-alive) and is listed in SKIP.

Usage:  python scripts/sync_backend.py [--check]
        --check exits 1 if the vendored copy is out of date (CI-friendly).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DST = ROOT / "deploy" / "innoforge_backend"

# Source trees mirrored verbatim into the backend.
TREES = ["gauntlet/**/*.py"]
FILES = ["verify_claims.py"]

# Paths inside the backend that are deliberately its own.
SKIP = {"server.py"}


def planned() -> dict[Path, bytes]:
    plan: dict[Path, bytes] = {}
    for pattern in TREES:
        for src in sorted(ROOT.glob(pattern)):
            if "__pycache__" in src.parts:
                continue
            rel = src.relative_to(ROOT)
            if str(rel).replace("\\", "/") in SKIP:
                continue
            plan[DST / rel] = src.read_bytes()
    for name in FILES:
        plan[DST / name] = (ROOT / name).read_bytes()
    return plan


def main() -> int:
    check = "--check" in sys.argv
    plan = planned()
    stale: list[str] = []
    for dest, data in plan.items():
        if dest.is_file() and dest.read_bytes() == data:
            continue
        stale.append(str(dest.relative_to(ROOT)).replace("\\", "/"))
        if not check:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    if check:
        if stale:
            print("backend copy is STALE:")
            for s in stale:
                print("  " + s)
            return 1
        print(f"backend copy is current ({len(plan)} files)")
        return 0
    print(f"synced {len(stale)} change(s); {len(plan)} files in "
          f"{DST.relative_to(ROOT)}")
    for s in stale:
        print("  " + s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
