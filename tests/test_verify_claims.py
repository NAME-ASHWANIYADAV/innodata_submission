"""Claims-audit tests: verify_claims recomputes from artifacts and catches drift,
and the committed demo-000 fixture stays internally consistent (ledger + certificate
+ claims.yaml + manifest), so `make demo` / `make regauntlet` cannot rot silently.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import yaml

import verify_claims
from gauntlet.fixture_factory import baseline_certificate
from gauntlet.s6_package import certificate as certmod
from gauntlet.s6_package import ledger as ledgermod
from gauntlet.schemas import LedgerRow, ReasonCode

REPO_ROOT = Path(__file__).resolve().parent.parent


def _mini_repo(root: Path) -> None:
    """Build a minimal auditable tree: 1 accepted + 2 rejected candidates."""
    cert = baseline_certificate("mini-000")
    certmod.save(cert, root / "graderside" / "mini-000" / "certificate.json")
    ledgermod.append(root / "ledger.csv", LedgerRow(
        candidate_id="mini-000", repo="acme-http", engine="excision",
        reason_code=ReasonCode.ACCEPTED, accepted=True, cost_usd=1.87))
    ledgermod.append(root / "ledger.csv", LedgerRow(
        candidate_id="mini-001", repo="acme-http", engine="excision", stage_died="S3",
        reason_code=ReasonCode.LEAKY_SPEC, accepted=False, cost_usd=0.21))
    ledgermod.append(root / "ledger.csv", LedgerRow(
        candidate_id="mini-002", repo="acme-http", engine="pr_mirror", stage_died="S4",
        reason_code=ReasonCode.LOW_KILL, accepted=False, cost_usd=0.33))
    (root / "claims.yaml").write_text(yaml.safe_dump({
        "candidates_total": 3,
        "certified": 1,
        "acceptance_rate": 0.3333,
        "mean_cost_accepted_usd": 1.87,
        "certificates_on_disk": 1,
        "certificates_passing_gates": 1,
        "cheaters_caught_rate": 1.0,
        "manual_interventions": 0,
    }), encoding="utf-8")


def test_verify_claims_matches_on_consistent_tree(tmp_path: Path):
    _mini_repo(tmp_path)
    assert verify_claims.main(tmp_path) == 0


def test_verify_claims_catches_inflated_claim(tmp_path: Path):
    _mini_repo(tmp_path)
    claims = yaml.safe_load((tmp_path / "claims.yaml").read_text(encoding="utf-8"))
    claims["acceptance_rate"] = 0.90  # slide inflation
    (tmp_path / "claims.yaml").write_text(yaml.safe_dump(claims), encoding="utf-8")
    assert verify_claims.main(tmp_path) == 2


def test_verify_claims_catches_manual_intervention_drift(tmp_path: Path):
    _mini_repo(tmp_path)
    cert = baseline_certificate("mini-000")
    cert = cert.model_copy(update={"provenance": cert.provenance.model_copy(
        update={"manual_interventions": 1})})
    certmod.save(cert, tmp_path / "graderside" / "mini-000" / "certificate.json")
    assert verify_claims.main(tmp_path) == 2  # "Manual interventions: 0" must be measured


def test_committed_demo_fixture_is_consistent():
    """The shipped fixture must audit clean from a fresh checkout."""
    assert (REPO_ROOT / "claims.yaml").is_file(), "run scripts/make_fixture.py"
    assert verify_claims.main(REPO_ROOT) == 0


def test_committed_demo_fixture_manifest_intact():
    cert = certmod.load(REPO_ROOT / "graderside" / "demo-000" / "certificate.json")
    assert cert.sha256_manifest, "fixture certificate must carry a manifest"
    assert certmod.verify_manifest(cert, REPO_ROOT) == []


def test_regauntlet_detects_fixture_tamper(tmp_path: Path):
    """Copy the fixture, tamper one byte, and the manifest names the file."""
    for rel in ("tasks/demo-000", "graderside/demo-000"):
        shutil.copytree(REPO_ROOT / rel, tmp_path / rel)
    cert = certmod.load(tmp_path / "graderside" / "demo-000" / "certificate.json")
    assert certmod.verify_manifest(cert, tmp_path) == []
    target = tmp_path / "tasks" / "demo-000" / "instruction.md"
    target.write_text(target.read_text(encoding="utf-8") + "\ntampered\n", encoding="utf-8")
    bad = certmod.verify_manifest(cert, tmp_path)
    assert bad and bad[0] == "HASH_MISMATCH tasks/demo-000/instruction.md"
