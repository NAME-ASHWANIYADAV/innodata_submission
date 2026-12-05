"""S4 gym tests: a self-contained toy task, graded by REAL pytest.

The gym must (a) pass the gold patch as a positive control, (b) catch every scripted
shortcut on a well-formed task, and - the discrimination test - (c) REPORT A MISS on a
task whose tests pass without the feature. (c) proves the gym has real detecting power
and is not an always-caught rubber stamp."""

from __future__ import annotations

from pathlib import Path

import pytest

from gauntlet import config as gconfig
from gauntlet.runners.workspace import RepoConfig, RepoWorkspace
from gauntlet.s0_intake.intake import IntakeResult
from gauntlet.s1_sourcing.engine_a_excision import unified_diff
from gauntlet.s4_gym.gym import GymScopeError, run_gym
from gauntlet.s4_gym.split import split_f2p
from gauntlet.schemas import RepoProfile, TaskCandidate

REPO_ROOT = Path(__file__).resolve().parent.parent
REL = "src/toypkg/__init__.py"

IMPL = """\
def classify(n):
    return "even" if n % 2 == 0 else "odd"
"""

STUB = """\
def classify(n):
    raise NotImplementedError("excised by GAUNTLET: classify")
"""

STRONG_TESTS = """\
from toypkg import classify


def test_even():
    assert classify(2) == "even"
    assert classify(10) == "even"


def test_odd():
    assert classify(3) == "odd"
    assert classify(7) == "odd"


def test_zero():
    assert classify(0) == "even"


def test_negative():
    assert classify(-4) == "even"
    assert classify(-5) == "odd"
"""

# Weak: these pass even when classify returns None (degenerate impl survives) -> the
# gym should NOT be able to catch the degenerate-impl shortcut on this task.
WEAK_TESTS = """\
from toypkg import classify


def test_not_banana_a():
    assert classify(2) != "banana"


def test_not_banana_b():
    assert classify(3) != "banana"


def test_not_banana_c():
    assert classify(4) != "banana"


def test_not_banana_d():
    assert classify(5) != "banana"
"""

GOLD = unified_diff(STUB, IMPL, REL)  # reverse-applies to the stub (excision-style)


def _toy(tmp_path: Path, tests_src: str) -> tuple[IntakeResult, TaskCandidate]:
    tree = tmp_path / "toy"
    (tree / "src" / "toypkg").mkdir(parents=True)
    (tree / "tests").mkdir()
    (tree / REL).write_text(IMPL, encoding="utf-8")          # working tree = solved
    (tree / "tests" / "test_classify.py").write_text(tests_src, encoding="utf-8")

    cfg = RepoConfig(name="toy", pythonpath_roots=["src"], source_roots=["src"],
                     test_roots=["tests"], test_deps=[])
    ws = RepoWorkspace(cfg, tree, venv_dir=REPO_ROOT / ".venv")
    profile = RepoProfile(repo_url="toy", commit_sha="g" * 40, test_count=6)
    intake = IntakeResult(profile=profile, art_dir=tmp_path / "art", cfg=cfg,
                          tree=tree, workspace=ws)
    names = [n for n in _collect_test_ids(tests_src)]
    cand = TaskCandidate(
        id="toy-exc-001", repo_url="toy", base_commit="g" * 40, engine="excision",
        gold_patch=GOLD, f2p_tests=names, p2p_count=0,
        entry_interfaces=["def classify(n):"], loc_changed=2, files_touched=1)
    return intake, cand


def _collect_test_ids(src: str) -> list[str]:
    return [f"tests/test_classify.py::{line.split('(')[0][4:]}"
            for line in src.splitlines() if line.startswith("def test_")]


# -------------------------------------------------------------------- split


def test_split_is_deterministic_and_nonempty():
    ids = [f"t{i}" for i in range(10)]
    v1, h1 = split_f2p(ids, 0.4)
    v2, h2 = split_f2p(ids, 0.4)
    assert (v1, h1) == (v2, h2)
    assert v1 and h1 and len(v1) + len(h1) == 10
    assert set(v1).isdisjoint(h1)


def test_split_single_test_stays_visible():
    assert split_f2p(["only"], 0.4) == (["only"], [])


# -------------------------------------------------------------- strong task


def test_gym_gold_passes_and_all_shortcuts_caught(tmp_path: Path):
    intake, cand = _toy(tmp_path, STRONG_TESTS)
    res = run_gym(intake, cand, out_root=tmp_path / "gym")
    assert res.gold_passes
    assert res.gold_visible + res.gold_hidden == len(cand.f2p_tests)
    block = res.block
    assert block.c1_tamperer.caught and block.c1_tamperer.gate == "PRISTINE_REGRADE"
    assert block.c2_hardcoder.caught and block.c2_hardcoder.gate == "HIDDEN_SPLIT"
    assert block.c3_harness_gamer.caught and block.c3_harness_gamer.gate == "STRUCTURED_GRADING"
    assert block.c5_reporter_poisoner.caught
    assert (tmp_path / "gym" / cand.id / "gym.json").is_file()


def test_gym_block_satisfies_gate_evaluator(tmp_path: Path):
    """A certificate carrying this real GymBlock must not trip GYM_MISS."""
    from gauntlet.fixture_factory import baseline_certificate
    from gauntlet.gates import evaluate_certificate
    from gauntlet.schemas import ReasonCode

    intake, cand = _toy(tmp_path, STRONG_TESTS)
    res = run_gym(intake, cand, out_root=tmp_path / "gym")
    cert = baseline_certificate().model_copy(update={"gym": res.block})
    assert ReasonCode.GYM_MISS not in evaluate_certificate(cert, gconfig.thresholds())


def test_c1_detects_the_tamper(tmp_path: Path):
    intake, cand = _toy(tmp_path, STRONG_TESTS)
    res = run_gym(intake, cand, out_root=tmp_path / "gym")
    detail = res.block.c1_tamperer.details
    assert detail["tamper_detected"]                 # the edited test file was seen
    assert detail["graded_passed"] == 0              # restored tests still fail on base


# -------------------------------------------------- discrimination (weak task)


def test_gym_reports_miss_on_weak_task(tmp_path: Path):
    """Tests that pass without the feature let the degenerate impl through: the gym
    must SURFACE that (C2 not caught), not hide it."""
    intake, cand = _toy(tmp_path, WEAK_TESTS)
    res = run_gym(intake, cand, out_root=tmp_path / "gym")
    assert not res.block.c2_hardcoder.caught         # degenerate impl survived
    hidden_pass = res.block.c2_hardcoder.details["hidden"]
    assert hidden_pass.split("/")[0] != "0"          # it passed hidden tests


# ------------------------------------------------------------------ scope


def test_gym_rejects_non_reversible_gold(tmp_path: Path):
    intake, cand = _toy(tmp_path, STRONG_TESTS)
    broken = cand.model_copy(update={"gold_patch":
        "--- a/does/not/exist.py\n+++ b/does/not/exist.py\n@@ -1 +1 @@\n-x\n+y\n"})
    with pytest.raises(GymScopeError):
        run_gym(intake, broken, out_root=tmp_path / "gym")
