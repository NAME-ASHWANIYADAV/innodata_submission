"""Static guards on the console frontend.

The console ships as plain scripts with no build step, so nothing would
otherwise catch a mistyped asset path, an icon name that renders an empty
SVG, or a page module that forgot to register its route. These checks are
cheap and run in the normal suite.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "gauntlet" / "console" / "static"
INDEX = STATIC / "index.html"

JS_FILES = sorted(STATIC.glob("*.js")) + sorted(STATIC.glob("pages/*.js"))


def _index() -> str:
    return INDEX.read_text(encoding="utf-8")


def test_every_referenced_asset_exists():
    """Each <script src> / <link href> in index.html resolves to a real file."""
    refs = re.findall(r'(?:src|href)="([^"#:]+)"', _index())
    missing = [r for r in refs if not (STATIC / r).is_file()]
    assert not missing, f"index.html references files that do not exist: {missing}"


def test_every_page_module_is_loaded_by_index():
    """A page module nobody loads is dead code; a 404 script is a console error."""
    loaded = set(re.findall(r'<script src="(pages/[^"]+)"', _index()))
    on_disk = {f"pages/{p.name}" for p in STATIC.glob("pages/*.js")}
    assert on_disk == loaded, (
        f"not loaded: {sorted(on_disk - loaded)}; "
        f"loaded but missing: {sorted(loaded - on_disk)}")


def test_every_page_module_registers_a_route():
    for path in sorted(STATIC.glob("pages/*.js")):
        text = path.read_text(encoding="utf-8")
        assert re.search(r"\bVIEWS\.\w+\s*=", text), \
            f"{path.name} registers no VIEWS entry"


def test_every_nav_destination_has_a_view():
    """The sidebar must not offer a route no module implements."""
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    nav = re.search(r"const NAV = \[(.*?)\n\];", app, re.DOTALL)
    assert nav, "could not find the NAV declaration in app.js"
    keys = set(re.findall(r'\["(\w+)",\s*"', nav.group(1)))
    registered = set()
    for path in STATIC.glob("pages/*.js"):
        registered |= set(re.findall(r"\bVIEWS\.(\w+)\s*=",
                                     path.read_text(encoding="utf-8")))
    assert keys <= registered, f"nav links with no view: {sorted(keys - registered)}"


def test_icon_names_all_exist():
    """icon('typo') renders an empty <svg> and fails silently in the browser."""
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    block = re.search(r"const LUCIDE = \{(.*?)\n\};", app, re.DOTALL)
    assert block, "could not find the LUCIDE map in app.js"
    known = set(re.findall(r'^\s*"?([\w-]+)"?:\s*\'', block.group(1), re.MULTILINE))
    assert known, "parsed no icon names out of LUCIDE"
    bad: list[str] = []
    for path in JS_FILES:
        for name in re.findall(r'\bicon\(\s*"([\w-]+)"', path.read_text(encoding="utf-8")):
            if name not in known:
                bad.append(f"{path.name}: {name}")
    assert not bad, f"icon() called with names missing from LUCIDE: {bad}"


def test_no_browser_dialogs():
    """Feedback goes through toast(); alert/confirm/prompt block the page."""
    bad = []
    for path in JS_FILES:
        text = path.read_text(encoding="utf-8")
        for call in re.findall(r"(?<![.\w])(alert|confirm|prompt)\s*\(", text):
            bad.append(f"{path.name}: {call}()")
    assert not bad, f"browser dialogs are not allowed: {bad}"


def test_pages_do_not_render_their_own_page_title():
    """The shell owns the page header; a page h1 would duplicate it."""
    bad = [p.name for p in STATIC.glob("pages/*.js")
           if re.search(r'el\(\s*"h1"', p.read_text(encoding="utf-8"))]
    assert not bad, f"page modules rendering their own <h1>: {bad}"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_all_javascript_parses():
    bad = []
    for path in JS_FILES:
        proc = subprocess.run(["node", "--check", str(path)], check=False,
                              capture_output=True, text=True, timeout=60)
        if proc.returncode != 0:
            bad.append(f"{path.name}: {proc.stderr.strip().splitlines()[:3]}")
    assert not bad, "JavaScript syntax errors:\n" + "\n".join(bad)


def test_deploy_copy_is_in_sync():
    """A stale deploy copy ships an old console to the judges."""
    for script in ("sync_frontend.py", "sync_backend.py"):
        proc = subprocess.run(["python", str(ROOT / "scripts" / script), "--check"],
                              check=False, capture_output=True, text=True,
                              cwd=ROOT, timeout=120)
        assert proc.returncode == 0, f"{script} --check failed:\n{proc.stdout}{proc.stderr}"
