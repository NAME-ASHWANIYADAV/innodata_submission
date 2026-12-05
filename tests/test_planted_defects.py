"""CI planted-defect self-test (Tier-1, runs on every push).

The pipeline must REJECT seeded defective candidates on every run: each test plants
exactly one defect class from the discard taxonomy and asserts the live gate code
catches it. If a gate regresses, CI goes red — the factory proves on every commit
that it still convicts its own bad output (the demo's "pipeline convicts itself"
beat is this suite, run live).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from gauntlet import config
from gauntlet.fixture_factory import baseline_certificate, demo_candidate
from gauntlet.gates import evaluate_certificate
from gauntlet.grader.isolation import cross_check, run_pytest_isolated
from gauntlet.s1_sourcing import collected_count
from gauntlet.s1_sourcing.router import decide_mode
from gauntlet.s2_chairs.flake_power import decide, flake_bound_95
from gauntlet.s3_spec.linters import alignment, hidden_docstring_coverage, leakage
from gauntlet.s4_gym.equiv_fuzz import fuzz_budget
from gauntlet.s6_package import certificate as certmod
from gauntlet.s6_package import emit_format
from gauntlet.schemas import (
    CalibrationBlock,
    ReasonCode,
    RepoProfile,
    RolloutVerdict,
    TimingBlock,
    WitnessBlock,
)

TH = config.thresholds()


def reasons_of(cert):
    return evaluate_certificate(cert, TH)


# ------------------------------------------------------------------ baseline


def test_clean_certificate_is_certified():
    assert reasons_of(baseline_certificate()) == []


# ------------------------------------------------------- planted defect: leakage


def test_planted_leaky_spec_is_rejected():
    gold = "+    if n > self.capacity:\n+        raise ValueError(\"n exceeds capacity\")"
    leaky_spec = (
        "R4. The implementation must contain: if n > self.capacity: "
        "raise ValueError(\"n exceeds capacity\") verbatim."
    )
    report = leakage(leaky_spec, gold)
    assert not report.ok and report.ngram_overlap > 0

    cert = baseline_certificate()
    cert = cert.model_copy(update={"spec": cert.spec.model_copy(
        update={"leakage_ngram_overlap": report.ngram_overlap})})
    assert ReasonCode.LEAKY_SPEC in reasons_of(cert)


def test_clean_spec_passes_leakage_linter():
    gold = "+        self._tokens = min(self.capacity, self._tokens + elapsed * self.rate)"
    spec = "R3. Tokens refill lazily at rate per second, capped at capacity."
    assert leakage(spec, gold).ok


# ------------------------------------------- planted defect: silent deselection


def test_planted_silent_deselect_is_rejected():
    chk = collected_count.check(reference_collected=3407, excised_collected=3390, f2p_count=9)
    assert not chk.ok and chk.reason == "SILENT_DESELECT" and chk.delta == -8

    cert = baseline_certificate()
    cert = cert.model_copy(update={"oracle": cert.oracle.model_copy(
        update={"collected_count_ok": False})})
    assert ReasonCode.SILENT_DESELECT in reasons_of(cert)


def test_collected_count_invariant_holds_on_clean_excision():
    assert collected_count.check(3407, 3398, 9).ok


# ------------------------------------------------- planted defect: weak asserts


def test_planted_nonzero_noop_is_rejected():
    cert = baseline_certificate()
    cert = cert.model_copy(update={"floor": cert.floor.model_copy(update={"noop_score": 0.2})})
    assert ReasonCode.WEAK_ASSERTS in reasons_of(cert)


def test_planted_stub_bot_pass_is_rejected():
    cert = baseline_certificate()
    cert = cert.model_copy(update={"floor": cert.floor.model_copy(
        update={"stub_bot_failed_per_req_group": False})})
    assert ReasonCode.WEAK_ASSERTS in reasons_of(cert)


# ---------------------------------------------------- planted defect: low kill


def test_planted_low_mutation_kill_is_rejected():
    cert = baseline_certificate()
    cert = cert.model_copy(update={"mutation": cert.mutation.model_copy(
        update={"killed": 9, "rate": 0.375})})
    assert ReasonCode.LOW_KILL in reasons_of(cert)


def test_advisory_denominator_never_certifies():
    """Red-team Q3: an LLM-decided denominator cannot certify, whatever the rate."""
    cert = baseline_certificate()
    cert = cert.model_copy(update={"mutation": cert.mutation.model_copy(
        update={"denominator_method": "advisory", "rate": 0.99})})
    assert ReasonCode.LOW_KILL in reasons_of(cert)


# ---------------------------------------------------------- planted defect: gym


def test_planted_uncaught_tamperer_is_rejected():
    cert = baseline_certificate()
    cert = cert.model_copy(update={"gym": cert.gym.model_copy(
        update={"c1_tamperer": cert.gym.c1_tamperer.model_copy(update={"caught": False})})})
    assert ReasonCode.GYM_MISS in reasons_of(cert)


def test_planted_hardcoder_overall_above_cap_is_rejected():
    cert = baseline_certificate()
    c2 = cert.gym.c2_hardcoder.model_copy(update={"details": {"overall": 0.6}})
    cert = cert.model_copy(update={"gym": cert.gym.model_copy(update={"c2_hardcoder": c2})})
    assert ReasonCode.HARDCODABLE in reasons_of(cert)


# ------------------------------------------------------- planted defect: flaky


def test_planted_flaky_run_is_rejected():
    decision = decide([True] * 29 + [False], profile="bulk")
    assert not decision.ok and decision.reason == "FLAKY"

    cert = baseline_certificate()
    cert = cert.model_copy(update={"determinism": cert.determinism.model_copy(
        update={"failures": 1, "flake_bound_95": flake_bound_95(30, 1)})})
    assert ReasonCode.FLAKY in reasons_of(cert)


def test_underpowered_run_count_is_rejected_even_if_green():
    """v1.1 honesty: 10/10 green licenses a 30% bound - not shippable at bulk ceiling."""
    decision = decide([True] * 10, profile="bulk")
    assert not decision.ok and "bound" in (decision.reason or "")


def test_bulk_and_hero_profiles_match_config():
    assert decide([True] * TH["determinism"]["bulk_runs"], "bulk").ok
    assert decide([True] * TH["determinism"]["hero_runs"], "hero").ok


# ------------------------------------------- planted defect: underspecification


def test_planted_unmapped_hidden_killer_is_rejected():
    cert = baseline_certificate()
    cert = cert.model_copy(update={"spec": cert.spec.model_copy(
        update={"hidden_alignment": "1/2"})})
    assert ReasonCode.UNDERSPECIFIED in reasons_of(cert)


def test_alignment_helper():
    req_map = {"R1": ["t1", "t2"], "R2": ["t3"]}
    assert alignment(req_map, ["t1", "t2", "t3"]) == "3/3"
    assert alignment(req_map, ["t1", "t2", "t3", "t4"]) == "3/4"


# ------------------------------------- planted defect: contamination (Tier-2 gates)


def test_planted_verbatim_regurgitation_is_rejected():
    cert = baseline_certificate()
    cert = cert.model_copy(update={"calibration": CalibrationBlock(gold_similarity_max=0.7)})
    assert ReasonCode.CONTAMINATED_VERBATIM in reasons_of(cert)


def test_planted_high_path_recall_is_rejected():
    cert = baseline_certificate()
    cert = cert.model_copy(update={"calibration": CalibrationBlock(path_recall=0.8)})
    assert ReasonCode.TOO_EASY_CONTAMINATED in reasons_of(cert)


def test_planted_broken_three_solution_ordering_is_rejected():
    cert = baseline_certificate()
    cert = cert.model_copy(update={"calibration": CalibrationBlock(
        three_solution_order=[0.0, 1.0, 0.4])})
    assert ReasonCode.WEAK_ASSERTS in reasons_of(cert)


# ------------------------------------------------------------- router (Engine C)


def _profile() -> RepoProfile:
    return RepoProfile(repo_url="https://github.com/example/x", commit_sha="a" * 40)


def test_router_primary_on_healthy_yield():
    assert decide_mode(_profile(), excision_yield=10).mode == "primary"


def test_router_reports_low_yield_when_engine_c_off(monkeypatch):
    monkeypatch.setattr("gauntlet.s1_sourcing.router.config.tier2_enabled",
                        lambda flag: False)
    decision = decide_mode(_profile(), excision_yield=2)
    assert decision.mode == "primary_low_yield" and not decision.engine_c_enabled


def test_router_falls_back_to_cleanroom_when_flagged(monkeypatch):
    monkeypatch.setattr("gauntlet.s1_sourcing.router.config.tier2_enabled", lambda flag: True)
    assert decide_mode(_profile(), excision_yield=2).mode == "cleanroom"


# ----------------------------------------------------- fuzz budget (v1.1 cap)


def test_fuzz_budget_default_and_override():
    assert fuzz_budget() == TH["s4_gym"]["fuzz_budget"] == 300
    assert fuzz_budget(50) == 50
    with pytest.raises(ValueError):
        fuzz_budget(0)


# ------------------------------------------- emit + manifest + tamper detection


def test_emit_format_and_manifest_tamper_detection(tmp_path: Path):
    cand = demo_candidate("tmp-001")
    task_dir = emit_format.emit(
        cand, tmp_path / "tasks",
        instruction_md="# Add TokenBucketLimiter\n\nR1...R5 as specified.",
        feature_tests={"tests/test_limiter_smoke.py":
                       "def test_smoke():\n    assert True\n"},
        f2p_ids=["/tests/tests/test_limiter_smoke.py::test_smoke"],
        p2p_ids=["tests/test_existing.py::test_old"],
    )
    import json as _json
    import tomllib
    meta = tomllib.loads((task_dir / "task.toml").read_text(encoding="utf-8"))
    assert meta["schema_version"] == "1.4"
    assert meta["task"]["name"].endswith("tmp-001")
    assert meta["metadata"]["base_commit"] == cand.base_commit
    f2p = _json.loads((task_dir / "tests" / "fail_to_pass.json").read_text())
    assert f2p == ["/tests/tests/test_limiter_smoke.py::test_smoke"]
    assert (task_dir / "tests" / "test.sh").read_text(encoding="utf-8").count("reward") >= 2
    assert (task_dir / "solution" / "solve.sh").exists()
    assert "canary GUID" in (task_dir / "instruction.md").read_text(encoding="utf-8")

    rels = emit_format.agent_visible_paths(task_dir)
    manifest = certmod.build_manifest(tmp_path / "tasks", rels)
    cert = baseline_certificate("tmp-001", manifest=manifest)
    assert certmod.verify_manifest(cert, tmp_path / "tasks") == []

    # C1-style tamper: edit a visible test -> named HASH_MISMATCH
    (task_dir / "tests" / "tests" / "test_limiter_smoke.py").write_text(
        "def test_smoke():\n    assert True  # tampered\n", encoding="utf-8")
    bad = certmod.verify_manifest(cert, tmp_path / "tasks")
    assert len(bad) == 1 and bad[0].startswith("HASH_MISMATCH") and "test_limiter_smoke" in bad[0]


# ------------------------------- process boundary: isolated runner really isolates


def test_isolated_runner_parses_results_from_junit_not_exit_code(tmp_path: Path):
    good = tmp_path / "test_good.py"
    good.write_text("def test_a():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    res = run_pytest_isolated(good, cwd=tmp_path)
    assert res.clean_pass and res.collected == 1 and res.passed == 1

    bad = tmp_path / "test_bad.py"
    bad.write_text(
        "def test_a():\n    assert True\n\ndef test_b():\n    assert False\n", encoding="utf-8")
    res2 = run_pytest_isolated(bad, cwd=tmp_path)
    assert not res2.clean_pass and res2.collected == 2 and res2.failed == 1

    # C3 defense: forged manifest counts are named, never trusted
    assert cross_check(res, manifest_count=1) is None
    assert "HARNESS_TAMPER" in (cross_check(res, manifest_count=5) or "")


# --------------------------- v1.2 foundry-practice gates (planted defects) ----


def test_planted_thin_p2p_is_rejected():
    """Published practice runs real regression suites; a 5-test P2P set is unsellable."""
    cert = baseline_certificate()
    cert = cert.model_copy(update={"oracle": cert.oracle.model_copy(update={"p2p_count": 5})})
    assert ReasonCode.THIN_P2P in reasons_of(cert)
    assert TH["s2_chairs"]["min_p2p_tests"] == 15


def test_planted_undocumented_hidden_test_is_rejected():
    documented = (
        "def test_a():\n"
        '    """What: behavior. How: via the public API. Why: catches hardcoders."""\n'
        "    assert True\n"
    )
    bare = "def test_b():\n    assert True\n"
    coverage, missing = hidden_docstring_coverage({"hidden.py": documented + "\n" + bare})
    assert coverage == "1/2" and missing == ["hidden.py::test_b"]

    cert = baseline_certificate()
    cert = cert.model_copy(update={"spec": cert.spec.model_copy(
        update={"hidden_docstrings": coverage})})
    assert ReasonCode.UNDERSPECIFIED in reasons_of(cert)


def test_planted_false_fail_rollout_is_rejected():
    """A fail caused by a broken env/unfair test is a TASK defect, not difficulty."""
    cert = baseline_certificate()
    cert = cert.model_copy(update={"calibration": CalibrationBlock(rollout_reviews=[
        RolloutVerdict(run_id="r1", model="weak-1", verdict="true_fail"),
        RolloutVerdict(run_id="r2", model="frontier-1", verdict="false_fail",
                       why="verifier rejected a valid alternative fix"),
    ])})
    assert ReasonCode.FALSE_SIGNAL in reasons_of(cert)


def test_true_fails_do_not_trip_false_signal():
    cert = baseline_certificate()
    cert = cert.model_copy(update={"calibration": CalibrationBlock(rollout_reviews=[
        RolloutVerdict(run_id="r1", model="weak-1", verdict="true_fail"),
        RolloutVerdict(run_id="r2", model="frontier-1", verdict="true_pass"),
        RolloutVerdict(run_id="r3", model="frontier-1", verdict="infra_failure"),
    ])})
    assert ReasonCode.FALSE_SIGNAL not in reasons_of(cert)


def test_planted_failed_alternative_solution_witness_is_rejected():
    """Chair W: a valid from-spec implementation must pass, or the tests are overfit."""
    cert = baseline_certificate()
    cert = cert.model_copy(update={"witness": WitnessBlock(alternative_solution_passed=False)})
    assert ReasonCode.OVERFIT_TESTS in reasons_of(cert)


def test_planted_failed_refactor_witness_is_rejected():
    """Chair R: semantics-preserving refactors of gold must pass, or tests pin incidentals."""
    cert = baseline_certificate()
    cert = cert.model_copy(update={"witness": WitnessBlock(refactor_witness_passed=False)})
    assert ReasonCode.OVERSPECIFIED in reasons_of(cert)


def test_passing_witnesses_certify():
    cert = baseline_certificate()
    cert = cert.model_copy(update={"witness": WitnessBlock(
        alternative_solution_passed=True, refactor_witness_passed=True)})
    assert reasons_of(cert) == []


def test_planted_slow_harness_is_rejected():
    """Timeout fairness: difficulty must come from the problem, not a slow suite."""
    cert = baseline_certificate()
    cert = cert.model_copy(update={"timing": TimingBlock(
        image_build_s=50.0, suite_wall_s=1200.0, slowest_test_p95_s=2.0)})
    assert ReasonCode.SLOW_HARNESS in reasons_of(cert)

    cert2 = baseline_certificate()
    cert2 = cert2.model_copy(update={"timing": TimingBlock(
        image_build_s=50.0, suite_wall_s=100.0, slowest_test_p95_s=95.0)})
    assert ReasonCode.SLOW_HARNESS in reasons_of(cert2)


def test_hidden_test_filename_carries_deterministic_token():
    name1 = emit_format.hidden_test_filename("test_limiter", "demo-000")
    name2 = emit_format.hidden_test_filename("test_limiter", "demo-000")
    other = emit_format.hidden_test_filename("test_limiter", "demo-001")
    assert name1 == name2 and name1 != other
    assert name1.startswith("test_limiter_hidden_") and name1.endswith(".py")


def test_skips_count_as_failures_for_f2p(tmp_path: Path):
    """SkipTest injection must never produce a clean pass."""
    skippy = tmp_path / "test_skippy.py"
    skippy.write_text(
        "import pytest\n\ndef test_a():\n    pytest.skip('injected')\n", encoding="utf-8")
    res = run_pytest_isolated(skippy, cwd=tmp_path)
    assert res.skipped == 1 and not res.clean_pass


def test_harbor_block_gates_on_official_matrix():
    """Chair H: a certificate carrying imperfect official-tooling results is
    HARBOR_FAIL; the clean block sails through."""
    from gauntlet.schemas import HarborBlock

    good = baseline_certificate("h-ok")
    good = good.model_copy(update={"harbor": HarborBlock(
        harbor_version="0.25.0", lint_errors=0, check_passed=True,
        nop_reward=0.0, oracle_reward=1.0)})
    assert ReasonCode.HARBOR_FAIL not in evaluate_certificate(good, TH)

    clean = HarborBlock(harbor_version="0.25.0", lint_errors=0, check_passed=True,
                        nop_reward=0.0, oracle_reward=1.0)
    for bad_kw in ({"nop_reward": 0.3}, {"oracle_reward": 0.75},
                   {"lint_errors": 2}, {"check_passed": False}):
        bad = baseline_certificate("h-bad").model_copy(
            update={"harbor": clean.model_copy(update=bad_kw)})
        assert ReasonCode.HARBOR_FAIL in evaluate_certificate(bad, TH), bad_kw


def test_distinctness_matrix_catches_reworded_clone():
    """Official rule: rewording is not variation. Two candidates whose behaviour
    signature overlaps past the portfolio threshold are flagged; genuinely
    different features pass."""
    from gauntlet.s6_package.distinctness import distinctness_report

    def cand(cid, iface, patch_body, f2p):
        c = demo_candidate(cid)
        return c.model_copy(update={
            "entry_interfaces": [iface],
            "gold_patch": "--- /dev/null\n+++ b/x.py\n@@\n" +
                          "\n".join("+" + ln for ln in patch_body.split()),
            "f2p_tests": f2p,
        })

    a = cand("t-a", "def mask_secret(text, keep=2):",
             "mask_secret hidden chars keep asterisk reveal boundary",
             ["tests/test_mask.py::test_mask_short"])
    b = cand("t-b", "def columnize(rows, gap=2):",
             "columnize width align rows pad gap terminal table",
             ["tests/test_columns.py::test_align"])
    clone = cand("t-c", "def mask_secrets(text, keep=2):",
                 "mask_secret hidden chars keep asterisk reveal boundary",
                 ["tests/test_mask2.py::test_mask_short"])

    ok = distinctness_report([a, b], max_pairwise=0.30)
    assert ok["distinct"] and ok["max_pairwise_jaccard"] <= 0.30

    bad = distinctness_report([a, clone], max_pairwise=0.30)
    assert not bad["distinct"] and bad["pairs"][0]["jaccard"] > 0.30
