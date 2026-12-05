"""Sync the console frontend into the deployable repository.

`gauntlet/console/static/` is the single source of truth. The deployed copy
differs in exactly two documented ways, applied here as explicit transforms
rather than by hand-editing a second copy (the two had already drifted once):

  1. it loads `config.js`, which carries the backend API base URL;
  2. the footer link to the Submission dossier is dropped (the page itself is
     already absent from the navigation in both copies).

A transform that matches nothing is a hard error: that means the source moved
and the deployed copy would silently stop differing in the way it must.

Usage:  python scripts/sync_frontend.py [--check]
        --check exits 1 if the deploy copy is out of date (CI-friendly).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "gauntlet" / "console" / "static"
DST = ROOT / "deploy" / "innoforge_frontend"

# Everything the console serves except the two files that need a transform.
# Globbed rather than listed, so a new page module or stylesheet is deployed
# automatically instead of being silently left behind.
VERBATIM_GLOBS = ["*.css", "*.html", "*.js", "pages/*.js", "pages/*.css", "fonts/*.woff2"]
TRANSFORMED_NAMES = ("index.html", "app.js")

APP_SCRIPT = '<script src="app.js"></script>'
FOOT_SUBMISSION = ',\n    el("a", { href: "#/about" }, "submission dossier")'


def _require(changed: bool, what: str) -> None:
    if not changed:
        raise SystemExit(f"sync_frontend: transform found nothing to change ({what}). "
                         "The source moved; update this script before deploying.")


def transform_index(text: str) -> str:
    """Deploy index.html: load config.js before app.js."""
    _require(APP_SCRIPT in text, "index.html app.js script tag")
    return text.replace(APP_SCRIPT,
                        '<script src="config.js"></script>\n' + APP_SCRIPT)


def transform_app_js(text: str) -> str:
    """Deploy app.js: drop the Submission link from the page footer."""
    _require(FOOT_SUBMISSION in text, "app.js footer submission link")
    return text.replace(FOOT_SUBMISSION, "")


TRANSFORMED = {"index.html": transform_index, "app.js": transform_app_js}


def planned_files() -> dict[Path, bytes]:
    """Every destination path mapped to the bytes it should contain."""
    plan: dict[Path, bytes] = {}
    for pattern in VERBATIM_GLOBS:
        for path in sorted(SRC.glob(pattern)):
            rel = path.relative_to(SRC)
            if rel.name in TRANSFORMED_NAMES and rel.parent == Path("."):
                continue  # handled below
            plan[DST / rel] = path.read_bytes()
    for name, fn in TRANSFORMED.items():
        plan[DST / name] = fn((SRC / name).read_text(encoding="utf-8")).encode("utf-8")
    return plan


def stale_deploy_files(plan: dict[Path, bytes]) -> list[Path]:
    """Deployed files the source no longer has - a rename leaves these behind."""
    keep = set(plan)
    out = []
    for pattern in ("*.css", "*.js", "pages/*.js", "pages/*.css", "fonts/*.woff2"):
        for path in sorted(DST.glob(pattern)):
            if path not in keep and path.name != "config.js":
                out.append(path)
    return out


def main() -> int:
    check = "--check" in sys.argv
    plan = planned_files()
    rel = lambda p: str(p.relative_to(ROOT)).replace("\\", "/")
    stale: list[str] = []
    for dest, data in plan.items():
        if dest.is_file() and dest.read_bytes() == data:
            continue
        stale.append(rel(dest))
        if not check:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    orphans = stale_deploy_files(plan)
    for path in orphans:
        stale.append(f"{rel(path)}  (removed: no longer in the source)")
        if not check:
            path.unlink()
    if check:
        if stale:
            print("deploy copy is STALE:")
            for s in stale:
                print("  " + s)
            return 1
        print(f"deploy copy is current ({len(plan)} files)")
        return 0
    print(f"synced {len(stale)} change(s); {len(plan)} files in {rel(DST)}")
    for s in stale:
        print("  " + s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
