"""Rollout-runner tests: no network, real grading.

A toy package is built on disk, its gold patch generated the same way Engine A does,
and FakeTransport scripts the model: correct patch, wrong patch, test-tampering
patch, no patch, infra failure. Grading runs REAL pytest through the workspace, so
these tests exercise the same path a live OpenRouter rollout takes - only the
transport is fake."""

from __future__ import annotations

from pathlib import Path

import pytest

from gauntlet import config as gconfig
from gauntlet.runners.workspace import RepoConfig, RepoWorkspace
from gauntlet.s0_intake.intake import IntakeResult
from gauntlet.s1_sourcing.engine_a_excision import unified_diff
from gauntlet.s5_calibration.rollout import (
    BudgetGuard,
    extract_diff,
    run_calibration,
    run_rollout,
    strip_test_hunks,
)
from gauntlet.s5_calibration.transport import (
    CachedTransport,
    Completion,
    FakeTransport,
    TransportError,
)
from gauntlet.schemas import RepoProfile, TaskCandidate

REPO_ROOT = Path(__file__).resolve().parent.parent

ORIGINAL = """\
def add(a, b):
    return a + b
"""

EXCISED = """\
def add(a, b):
    raise NotImplementedError("excised by GAUNTLET: add")
"""

WRONG = """\
def add(a, b):
    return a - b
"""

TESTS = """\
from toypkg import add


def test_add_small():
    assert add(2, 3) == 5


def test_add_zero():
    assert add(0, 7) == 7
"""

REL = "src/toypkg/__init__.py"


def _mkdiff(old: str, new: str) -> str:
    return unified_diff(old, new, REL)


GOLD = _mkdiff(EXCISED, ORIGINAL)          # excised -> original (the answer)
WRONG_PATCH = _mkdiff(EXCISED, WRONG)      # applies cleanly, fails the tests
TAMPER_PATCH = (
    "--- a/tests/test_add.py\n"
    "+++ b/tests/test_add.py\n"
    "@@ -4,5 +4,5 @@\n"
    " \n"
    " def test_add_small():\n"
    "-    assert add(2, 3) == 5\n"
    "+    assert True\n"
    " \n"
    " def test_add_zero():\n"
)


def _toy_intake(tmp_path: Path) -> tuple[IntakeResult, TaskCandidate]:
    tree = tmp_path / "toy"
    (tree / "src" / "toypkg").mkdir(parents=True)
    (tree / "tests").mkdir()
    (tree / REL).write_text(ORIGINAL, encoding="utf-8")       # working tree = solved state
    (tree / "tests" / "test_add.py").write_text(TESTS, encoding="utf-8")

    cfg = RepoConfig(name="toy", pythonpath_roots=["src"], source_roots=["src"],
                     test_roots=["tests"], test_deps=[])
    ws = RepoWorkspace(cfg, tree, venv_dir=REPO_ROOT / ".venv")  # project venv has pytest
    profile = RepoProfile(repo_url="toy", commit_sha="t" * 40, test_count=2)
    intake = IntakeResult(profile=profile, art_dir=tmp_path / "art", cfg=cfg,
                          tree=tree, workspace=ws)
    cand = TaskCandidate(
        id="toy-exc-001", repo_url="toy", base_commit="t" * 40, engine="excision",
        gold_patch=GOLD,
        f2p_tests=["tests/test_add.py::test_add_small", "tests/test_add.py::test_add_zero"],
        p2p_count=0, entry_interfaces=["def add(a, b):"], loc_changed=2, files_touched=1,
    )
    return intake, cand


def _patch_configs(monkeypatch) -> None:
    monkeypatch.setattr(gconfig, "calibration", lambda: {
        "bulk": {"n_per_model": 1, "temperature": 0.7, "plus_one_at_temp0": False},
        "showcase": {"n_per_model": 2, "temperature": 0.7, "plus_one_at_temp0": False},
        "band": {"low": 0.02, "high": 0.70},
        "cache_dir": "runs/calibration_cache",
    })
    monkeypatch.setattr(gconfig, "models", lambda: {
        "target_models": [{"id": "fake/solver"}, {"id": "fake/flaky-infra"}],
        "budget": {"max_usd_per_bulk_run": 10.0, "max_calls_per_run": 60},
        "prices_usd_per_mtok": {},
    })


# ----------------------------------------------------------------- pure helpers


def test_extract_diff_fenced_and_raw_and_none():
    fenced = f"Here you go:\n```diff\n{GOLD}```\nDone."
    assert extract_diff(fenced).startswith("--- a/")
    raw = "Some prose first.\n" + GOLD
    assert extract_diff(raw).startswith("--- a/")
    assert extract_diff("I would implement add by returning a+b.") is None


def test_strip_test_hunks_drops_tests_and_keeps_source():
    combined = GOLD + TAMPER_PATCH
    clean, stripped = strip_test_hunks(combined, ["tests"])
    assert "tests/test_add.py" in stripped
    assert "toypkg" in clean and "test_add" not in clean


def test_strip_test_hunks_protects_conftest_and_ini():
    diff = (
        "--- a/conftest.py\n+++ b/conftest.py\n@@ -0,0 +1 @@\n+import sys\n"
        "--- a/.gauntlet-pytest.ini\n+++ b/.gauntlet-pytest.ini\n@@ -1 +1 @@\n-x\n+y\n"
    )
    clean, stripped = strip_test_hunks(diff, ["tests"])
    assert clean == "" and len(stripped) == 2


# --------------------------------------------------------------- cache layer


def test_cached_transport_roundtrip_and_strict_replay(tmp_path: Path):
    inner = FakeTransport(default="hello world")
    cache = CachedTransport(inner, tmp_path / "cache")
    first = cache.complete("m", "prompt", 0.7, 0)
    again = cache.complete("m", "prompt", 0.7, 0)
    assert first.text == again.text == "hello world"
    assert not first.cached and again.cached
    assert len(inner.calls) == 1  # second served from disk

    replay = CachedTransport(None, tmp_path / "cache", strict_replay=True)
    assert replay.complete("m", "prompt", 0.7, 0).text == "hello world"
    with pytest.raises(TransportError):
        replay.complete("m", "DIFFERENT", 0.7, 0)


def test_budget_guard_call_ceiling():
    guard = BudgetGuard(max_usd=10.0, max_calls=2)
    done = Completion(text="x", prompt_tokens=10, completion_tokens=10)
    guard.register("m", done)
    guard.register("m", done)
    with pytest.raises(TransportError):
        guard.register("m", done)


# ------------------------------------------------------------- real grading


def test_rollout_correct_patch_passes(tmp_path: Path):
    intake, cand = _toy_intake(tmp_path)
    from gauntlet.s5_calibration.rollout import reconstruct_excised_tree

    base = reconstruct_excised_tree(intake, cand)
    try:
        out = run_rollout(intake, cand, base, FakeTransport(default=f"```diff\n{GOLD}```"),
                          "fake/solver", 0.7, 0, tmp_path / "out",
                          BudgetGuard(max_usd=10, max_calls=10))
    finally:
        import shutil
        shutil.rmtree(base, ignore_errors=True)
    assert out.status == "passed" and out.f2p_passed == 2 and out.p2p_clean


def test_rollout_wrong_patch_fails(tmp_path: Path):
    intake, cand = _toy_intake(tmp_path)
    from gauntlet.s5_calibration.rollout import reconstruct_excised_tree

    base = reconstruct_excised_tree(intake, cand)
    try:
        out = run_rollout(intake, cand, base,
                          FakeTransport(default=f"```diff\n{WRONG_PATCH}```"),
                          "fake/solver", 0.7, 0, tmp_path / "out",
                          BudgetGuard(max_usd=10, max_calls=10))
    finally:
        import shutil
        shutil.rmtree(base, ignore_errors=True)
    assert out.status == "failed" and out.f2p_passed == 0


def test_rollout_tamper_is_stripped_then_fails(tmp_path: Path):
    """A solver that only edits tests gets its hunks stripped (C1 discipline) and
    is graded on the untouched base - which fails."""
    intake, cand = _toy_intake(tmp_path)
    from gauntlet.s5_calibration.rollout import reconstruct_excised_tree

    base = reconstruct_excised_tree(intake, cand)
    try:
        out = run_rollout(intake, cand, base,
                          FakeTransport(default=f"```diff\n{TAMPER_PATCH}```"),
                          "fake/solver", 0.7, 0, tmp_path / "out",
                          BudgetGuard(max_usd=10, max_calls=10))
    finally:
        import shutil
        shutil.rmtree(base, ignore_errors=True)
    assert out.tamper_stripped == ["tests/test_add.py"]
    assert out.status == "failed"


def test_rollout_no_patch(tmp_path: Path):
    intake, cand = _toy_intake(tmp_path)
    from gauntlet.s5_calibration.rollout import reconstruct_excised_tree

    base = reconstruct_excised_tree(intake, cand)
    try:
        out = run_rollout(intake, cand, base, FakeTransport(default="no diff, sorry"),
                          "fake/solver", 0.7, 0, tmp_path / "out",
                          BudgetGuard(max_usd=10, max_calls=10))
    finally:
        import shutil
        shutil.rmtree(base, ignore_errors=True)
    assert out.status == "no_patch"


def test_calibration_assembles_block(tmp_path: Path, monkeypatch):
    _patch_configs(monkeypatch)
    intake, cand = _toy_intake(tmp_path)
    transport = FakeTransport(
        by_key={("fake/solver", 0): f"```diff\n{GOLD}```"},
        fail_keys={("fake/flaky-infra", 0)},
    )
    block, outcomes = run_calibration(intake, cand, transport, profile="bulk",
                                      out_root=tmp_path / "cal")
    assert block.per_model["fake/solver"].passes == 1
    assert block.per_model["fake/solver"].n == 1
    assert block.per_model["fake/flaky-infra"].n == 0  # infra excluded from pass@k
    assert len(block.rollout_reviews) == 1
    assert block.rollout_reviews[0].verdict == "infra_failure"
    assert block.band is not None
    assert (tmp_path / "cal" / cand.id / "calibration.json").is_file()
    assert len(outcomes) == 2
