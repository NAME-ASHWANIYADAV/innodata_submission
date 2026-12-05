"""Engine C cleanroom tests: FakeTransport plays all three roles; grading is REAL
pytest on a toy package, so the full conviction loop (COUNT/GREEN/GUARDS/RED) runs
exactly as it would with live models — only the transport is scripted."""

from __future__ import annotations

from pathlib import Path

import pytest

from gauntlet.runners.workspace import RepoConfig, RepoWorkspace
from gauntlet.s0_intake.intake import IntakeResult
from gauntlet.s1_sourcing.engine_c_cleanroom import (
    new_file_diff,
    parse_spec,
    run_cleanroom,
)
from gauntlet.s5_calibration.transport import FakeTransport
from gauntlet.schemas import RepoProfile

REPO_ROOT = Path(__file__).resolve().parent.parent

PKG = """\
def add(a, b):
    return a + b
"""

EXISTING_TESTS = """\
from toypkg import add


def test_add_small():
    assert add(2, 3) == 5
"""

SPEC = """\
## Feature
Clamp a value into an inclusive range.

## Requirements
R1. clamp(value, low, high) returns value when low <= value <= high.
R2. clamp returns low when value < low, and high when value > high.
R3. clamp raises ValueError when low > high.

## Interface
target_file: src/toypkg/ext.py
def clamp(value, low, high)

## Out of scope
Vectorized inputs.
"""

IMPL_OK = """\
Here is the implementation:
```diff
--- /dev/null
+++ b/src/toypkg/ext.py
@@ -0,0 +1,8 @@
+def clamp(value, low, high):
+    if low > high:
+        raise ValueError("low > high")
+    if value < low:
+        return low
+    if value > high:
+        return high
+    return value
```
"""

IMPL_WRONG = IMPL_OK.replace("    return low\n", "    return high\n")

TESTS_OK = '''\
```python
from toypkg.ext import clamp
import pytest


def test_clamp_inside():
    """What: in-range values pass through. How: clamp(5,0,10). Why: R1."""
    assert clamp(5, 0, 10) == 5


def test_clamp_bounds():
    """What: out-of-range values snap to bounds. How: both sides. Why: R2."""
    assert clamp(-1, 0, 10) == 0
    assert clamp(99, 0, 10) == 10


def test_clamp_invalid_range():
    """What: inverted ranges are rejected. How: low>high. Why: R3."""
    with pytest.raises(ValueError):
        clamp(1, 5, 2)
```
'''

TESTS_WEAK = """\
```python
def test_trivial():
    \"\"\"What: nothing. How: nothing. Why: planted weak test.\"\"\"
    assert True
```
"""


def _toy_intake(tmp_path: Path) -> IntakeResult:
    tree = tmp_path / "toy"
    (tree / "src" / "toypkg").mkdir(parents=True)
    (tree / "tests").mkdir()
    (tree / "src" / "toypkg" / "__init__.py").write_text(PKG, encoding="utf-8")
    (tree / "tests" / "test_add.py").write_text(EXISTING_TESTS, encoding="utf-8")
    cfg = RepoConfig(name="toy", pythonpath_roots=["src"], source_roots=["src"],
                     test_roots=["tests"], test_deps=[])
    ws = RepoWorkspace(cfg, tree, venv_dir=REPO_ROOT / ".venv")
    profile = RepoProfile(repo_url="toy", commit_sha="c" * 40, test_count=1)
    return IntakeResult(profile=profile, art_dir=tmp_path / "art", cfg=cfg,
                        tree=tree, workspace=ws)


def _enable_engine_c(monkeypatch, tmp_root: Path) -> None:
    monkeypatch.setattr(
        "gauntlet.s1_sourcing.engine_c_cleanroom.gconfig.tier2_enabled",
        lambda flag: flag == "engine_c_cleanroom")
    monkeypatch.setattr(
        "gauntlet.s1_sourcing.engine_c_cleanroom.gconfig.models",
        lambda: {"cleanroom_model": "fake/architect"})
    monkeypatch.setattr(
        "gauntlet.s1_sourcing.engine_c_cleanroom.gconfig.ROOT", tmp_root)


def test_parse_spec_and_new_file_diff():
    target, sigs = parse_spec(SPEC)
    assert target == "src/toypkg/ext.py"
    assert sigs == ["def clamp(value, low, high)"]
    diff = new_file_diff("tests/test_x.py", "def test_a():\n    assert True\n")
    assert diff.startswith("--- /dev/null\n+++ b/tests/test_x.py\n")


def test_cleanroom_happy_path(tmp_path: Path, monkeypatch):
    _enable_engine_c(monkeypatch, tmp_path / "root")
    intake = _toy_intake(tmp_path)
    transport = FakeTransport(by_key={
        ("fake/architect", 3): SPEC,
        ("fake/architect", 4): IMPL_OK,
        ("fake/architect", 5): TESTS_OK,
    })
    accepted, out_dir = run_cleanroom(intake, transport, n_candidates=1)
    assert len(accepted) == 1
    cand = accepted[0]
    assert cand.engine == "cleanroom"
    assert len(cand.f2p_tests) == 3            # execution-derived blind tests
    assert "test_cleanroom_hidden_" in cand.test_patch  # token-suffixed filename
    assert cand.feature_last_commit_date is None        # feature never existed anywhere
    assert "barrier manifests" in cand.provenance_note
    assert (out_dir / "candidates" / f"{cand.id}.json").is_file()


def test_cleanroom_wrong_impl_rejected_as_underspecified(tmp_path: Path, monkeypatch):
    """Blind cross-validation: the implementation fails tests it never saw."""
    _enable_engine_c(monkeypatch, tmp_path / "root")
    intake = _toy_intake(tmp_path)
    transport = FakeTransport(by_key={
        ("fake/architect", 3): SPEC,
        ("fake/architect", 4): IMPL_WRONG,
        ("fake/architect", 5): TESTS_OK,
    })
    accepted, out_dir = run_cleanroom(intake, transport, n_candidates=1)
    assert accepted == []
    ledger = (out_dir / "ledger.csv").read_text(encoding="utf-8")
    assert "UNDERSPECIFIED" in ledger


def test_cleanroom_weak_tests_rejected(tmp_path: Path, monkeypatch):
    """Tests that pass WITHOUT the implementation cannot certify anything."""
    _enable_engine_c(monkeypatch, tmp_path / "root")
    intake = _toy_intake(tmp_path)
    transport = FakeTransport(by_key={
        ("fake/architect", 3): SPEC,
        ("fake/architect", 4): IMPL_OK,
        ("fake/architect", 5): TESTS_WEAK,
    })
    accepted, out_dir = run_cleanroom(intake, transport, n_candidates=1)
    assert accepted == []
    assert "WEAK_ASSERTS" in (out_dir / "ledger.csv").read_text(encoding="utf-8")


def test_cleanroom_requires_tier2_flag(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "gauntlet.s1_sourcing.engine_c_cleanroom.gconfig.tier2_enabled",
        lambda flag: False)
    intake = _toy_intake(tmp_path)
    with pytest.raises(RuntimeError, match="Tier-2"):
        run_cleanroom(intake, FakeTransport(), n_candidates=1)
