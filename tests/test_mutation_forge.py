"""Chair M + forge-support tests on the toy task (real pytest grading)."""

from __future__ import annotations

from pathlib import Path

from gauntlet.runners.workspace import RepoConfig, RepoWorkspace
from gauntlet.s0_intake.intake import IntakeResult
from gauntlet.s1_sourcing.engine_a_excision import unified_diff
from gauntlet.s3_spec.linters import leakage
from gauntlet.s4_gym.mutation import generate_mutants, run_mutation_chair
from gauntlet.s6_package.forge import template_spec
from gauntlet.schemas import RepoProfile, TaskCandidate

REPO_ROOT = Path(__file__).resolve().parent.parent
REL = "src/toypkg/__init__.py"

IMPL = """\
def classify(n):
    if n % 2 == 0:
        return "even"
    return "odd"
"""

STUB = """\
def classify(n):
    raise NotImplementedError("excised by GAUNTLET: classify")
"""

TESTS = """\
from toypkg import classify


def test_even():
    assert classify(2) == "even"
    assert classify(0) == "even"


def test_odd():
    assert classify(3) == "odd"
    assert classify(-1) == "odd"
"""

GOLD = unified_diff(STUB, IMPL, REL)


def _toy(tmp_path: Path) -> tuple[IntakeResult, TaskCandidate]:
    tree = tmp_path / "toy"
    (tree / "src" / "toypkg").mkdir(parents=True)
    (tree / "tests").mkdir()
    (tree / REL).write_text(IMPL, encoding="utf-8")
    (tree / "tests" / "test_classify.py").write_text(TESTS, encoding="utf-8")
    cfg = RepoConfig(name="toy", pythonpath_roots=["src"], source_roots=["src"],
                     test_roots=["tests"], test_deps=[])
    ws = RepoWorkspace(cfg, tree, venv_dir=REPO_ROOT / ".venv")
    intake = IntakeResult(
        profile=RepoProfile(repo_url="toy", commit_sha="m" * 40, test_count=2),
        art_dir=tmp_path / "art", cfg=cfg, tree=tree, workspace=ws)
    cand = TaskCandidate(
        id="toy-exc-001", repo_url="toy", base_commit="m" * 40, engine="excision",
        gold_patch=GOLD,
        f2p_tests=["tests/test_classify.py::test_even",
                   "tests/test_classify.py::test_odd"],
        p2p_count=0, entry_interfaces=["def classify(n):"],
        loc_changed=4, files_touched=1,
        provenance_note="excised functions: classify")
    return intake, cand


def test_generate_mutants_scopes_to_gold_functions(tmp_path: Path):
    intake, cand = _toy(tmp_path)
    mutants = generate_mutants(intake.tree, cand, max_mutants=60)
    assert mutants, "mutable sites must be found inside the gold function"
    assert all(m.qualname == "classify" for m in mutants)
    ops = {m.operator for m in mutants}
    assert "cmp_flip" in ops and "const_int" in ops


def test_mutation_chair_kills_behavioral_mutants(tmp_path: Path):
    intake, cand = _toy(tmp_path)
    block = run_mutation_chair(intake, cand, out_root=tmp_path / "mut")
    assert block.denominator_method == "executable"
    assert block.nonequiv > 0
    # flipping parity logic or constants in classify must break these tests
    assert block.killed >= 1
    assert 0.0 <= block.rate <= 1.0
    assert (tmp_path / "mut" / cand.id / "mutation.json").is_file()


def test_template_spec_aligned_and_leak_free(tmp_path: Path):
    _intake, cand = _toy(tmp_path)
    spec = template_spec(cand)
    assert spec.rejected is None
    # alignment holds by construction on both splits
    for a in (spec.alignment_map, spec.hidden_alignment):
        left, right = a.split("/")
        assert left == right
    # and the template quotes no implementation code
    assert leakage(spec.instruction_md, cand.gold_patch).ok
    assert "machine-templated" in spec.instruction_md


def test_manifest_excludes_stale_certificate(tmp_path: Path):
    """Re-forging a task must not sweep the prior certificate into its own
    manifest - that entry self-invalidates the moment the new cert is saved
    (caught live on the first re-forge of cachetools-exc-003)."""
    from gauntlet.s6_package.forge import grader_manifest_rels

    grader = tmp_path / "graderside" / "t-001"
    grader.mkdir(parents=True)
    (grader / "hidden_test_ab12.py").write_text("def test_h(): pass\n")
    (grader / "hidden_ids.json").write_text("[]")
    (grader / "certificate.json").write_text("{}")  # stale, from a prior forge
    rels = grader_manifest_rels(tmp_path, grader)
    assert rels == ["graderside/t-001/hidden_ids.json",
                    "graderside/t-001/hidden_test_ab12.py"]
