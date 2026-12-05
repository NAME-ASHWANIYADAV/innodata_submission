"""Contract tests: the type-locked schemas round-trip, and the working math is right."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from gauntlet.fixture_factory import baseline_certificate, demo_candidate
from gauntlet.s5_calibration.banding import effective_n, in_band, wilson_interval
from gauntlet.schemas import Certificate, LedgerRow, ReasonCode, TaskCandidate


def test_task_candidate_roundtrip():
    cand = demo_candidate()
    again = TaskCandidate.model_validate_json(cand.model_dump_json())
    assert again == cand
    assert again.engine == "excision"


def test_certificate_roundtrip():
    cert = baseline_certificate(manifest={"tasks/demo-000/instruction.md": "0" * 64})
    again = Certificate.model_validate_json(cert.model_dump_json())
    assert again == cert
    assert again.schema_version == "1.1"
    assert again.signature is None  # optional by design (v1.1 trust = manifest + replay)


def test_unknown_fields_rejected():
    cand = demo_candidate().model_dump()
    cand["surprise"] = 1
    with pytest.raises(ValidationError):
        TaskCandidate.model_validate(cand)


def test_ledger_row_reason_codes():
    row = LedgerRow(candidate_id="x", repo="r", engine="excision",
                    reason_code=ReasonCode.LEAKY_SPEC, accepted=False)
    assert row.reason_code.value == "LEAKY_SPEC"
    with pytest.raises(ValidationError):
        LedgerRow(candidate_id="x", repo="r", engine="excision",
                  reason_code="NOT_A_CODE", accepted=False)


# ------------------------------------------------------------------ banding math


def test_wilson_interval_sanity():
    lo, hi = wilson_interval(1, 3)
    assert 0.0 <= lo < 1 / 3 < hi <= 1.0
    lo0, hi0 = wilson_interval(0, 30)
    assert lo0 == 0.0 and 0.0 < hi0 < 0.2


def test_effective_n_collapses_identical_completions():
    assert effective_n(["same", "same", "same"]) == 1
    assert effective_n(["a", "a", "b"]) == 2


def test_band_overlap_rule():
    ships, _ = in_band(1, 3)            # wide interval, intersects 2-70%
    assert ships
    ships_hi, _ = in_band(20, 20)       # Wilson lower bound ~0.84 > 0.70 -> too easy
    assert not ships_hi
    ships_lo, _ = in_band(0, 200)       # upper bound ~1.9% < 2% -> too hard
    assert not ships_lo
