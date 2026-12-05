"""Build the submission zip: source + sample outputs + validation evidence.

Allowlist-driven so a secret can never ride along: .env, virtualenvs, caches and
scratch checkouts are structurally excluded, and the script fails hard if any
excluded name is found inside the archive afterward.

Usage: python scripts/build_pack.py  ->  dist/gauntlet-<version>-submission.zip
"""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gauntlet import __version__

# Directories copied whole (recursively), relative to the repo root.
INCLUDE_DIRS = [
    "gauntlet",
    "tests",
    "config",
    "docs",
    "scripts",
    "tasks",
    "graderside",
    "runs/mine",
    "runs/gym",
    "runs/mutation",
    "runs/calibration",
    "runs/calibration_cache",
    "runs/forge",
    "runs/intake",
    "runs/docker",
]

# Individual files at the root.
INCLUDE_FILES = [
    "README.md",
    "SUBMISSION.md",
    "INNODATA_TRACK1_CHAMPIONSHIP_DOSSIER.md",
    "claims.yaml",
    "ledger.csv",
    "verify_claims.py",
    "pyproject.toml",
    "uv.lock",
    "Makefile",
    ".gitignore",
]

# Names that must never appear in the archive, wherever they live.
FORBIDDEN = {".env", ".venv", "__pycache__", ".pytest_cache", "venvs",
             "dryrun_repos", ".claude", "node_modules"}


def _iter_files() -> list[Path]:
    out: list[Path] = []
    for rel in INCLUDE_FILES:
        p = ROOT / rel
        if p.is_file():
            out.append(p)
    for rel in INCLUDE_DIRS:
        base = ROOT / rel
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_file() and not (FORBIDDEN & set(p.parts)):
                out.append(p)
    return out


def main() -> int:
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    target = dist / f"gauntlet-{__version__}-submission.zip"
    files = _iter_files()
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in files:
            zf.write(p, p.relative_to(ROOT).as_posix())
    # Post-conditions: nothing forbidden inside, key artifacts present.
    with zipfile.ZipFile(target) as zf:
        names = zf.namelist()
        bad = [n for n in names if FORBIDDEN & set(n.split("/"))]
        if bad:
            target.unlink()
            raise SystemExit(f"FORBIDDEN entries in archive: {bad[:5]}")
        for required in ("SUBMISSION.md", "claims.yaml", "verify_claims.py",
                         "graderside/cachetools-exc-003/certificate.json",
                         "gauntlet/console/static/index.html"):
            if required not in names:
                target.unlink()
                raise SystemExit(f"missing required entry: {required}")
    mb = target.stat().st_size / 1e6
    print(f"PACKED {target.relative_to(ROOT)}  ({len(files)} files, {mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
