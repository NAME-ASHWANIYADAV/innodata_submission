"""S3 spec-synthesis tests: FakeTransport authors the spec; the deterministic
linters (leakage, visible+hidden alignment) gate it for real, including the
one-retry-with-feedback loop."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from gauntlet import config as gconfig
from gauntlet.s1_sourcing.engine_a_excision import unified_diff
from gauntlet.s3_spec.specgen import generate_spec
from gauntlet.s5_calibration.transport import FakeTransport
from gauntlet.schemas import TaskCandidate

# The spec author model comes from config/models.yaml; keying fakes on the live
# value keeps these tests valid across model swaps.
SPEC_MODEL = str(gconfig.models().get("cleanroom_model", "anthropic/claude-sonnet-5.5"))

REL = "src/toypkg/__init__.py"
IMPL = 'def classify(n):\n    return "even" if n % 2 == 0 else "odd"\n'
STUB = 'def classify(n):\n    raise NotImplementedError("excised by GAUNTLET: classify")\n'
GOLD = unified_diff(STUB, IMPL, REL)

T1 = "tests/test_classify.py::test_even"
T2 = "tests/test_classify.py::test_odd"

GOOD = """\
## Problem
Classify integers by parity.

## Requirements
R1. classify(n) returns the string "even" for even n.
R2. classify(n) returns the string "odd" for odd n.

## Interface
def classify(n) in src/toypkg/__init__.py

## Out of scope
Non-integer inputs.

```json
{"R1": ["tests/test_classify.py::test_even"], "R2": ["tests/test_classify.py::test_odd"]}
```
"""

LEAKY = GOOD.replace(
    "## Out of scope",
    'Implementation hint: return "even" if n % 2 == 0 else "odd"\n\n## Out of scope')

PARTIAL = GOOD.replace(
    '"R2": ["tests/test_classify.py::test_odd"]', '"R2": []')


def _setup(tmp_path: Path):
    tree = tmp_path / "toy"
    (tree / "src" / "toypkg").mkdir(parents=True)
    (tree / "tests").mkdir()
    (tree / REL).write_text(IMPL, encoding="utf-8")
    (tree / "tests" / "test_classify.py").write_text(
        "from toypkg import classify\n\n\ndef test_even():\n    assert classify(2) == 'even'\n\n\n"
        "def test_odd():\n    assert classify(3) == 'odd'\n", encoding="utf-8")
    intake = SimpleNamespace(tree=tree)
    cand = TaskCandidate(
        id="toy-exc-001", repo_url="toy", base_commit="s" * 40, engine="excision",
        gold_patch=GOLD, f2p_tests=[T1, T2], p2p_count=0,
        entry_interfaces=["def classify(n):"], loc_changed=2, files_touched=1)
    return intake, cand


def test_good_spec_accepted(tmp_path: Path):
    intake, cand = _setup(tmp_path)
    transport = FakeTransport(default=GOOD)
    res = generate_spec(intake, cand, transport, out_root=tmp_path / "spec")
    assert res.rejected is None
    assert res.leakage_overlap == 0
    assert res.alignment_map.split("/")[0] == res.alignment_map.split("/")[1]
    assert res.hidden_alignment.split("/")[0] == res.hidden_alignment.split("/")[1]
    assert res.regen_count == 0
    assert len(res.prompt_manifest) == 64
    assert (tmp_path / "spec" / cand.id / "instruction.md").is_file()


def test_leaky_spec_gets_feedback_then_rejected(tmp_path: Path):
    """First draft quotes the hidden implementation; the retry (scripted to stay
    leaky) is rejected LEAKY_SPEC with the regen counted."""
    intake, cand = _setup(tmp_path)
    transport = FakeTransport(by_key={(SPEC_MODEL, 0): LEAKY,
                                      (SPEC_MODEL, 1): LEAKY})
    res = generate_spec(intake, cand, transport)
    assert res.rejected == "LEAKY_SPEC"
    assert res.regen_count == 1
    assert res.leakage_overlap > 0
    # the retry prompt carried the reviewer feedback
    assert len(transport.calls) == 2


def test_leaky_first_draft_recovers_on_retry(tmp_path: Path):
    intake, cand = _setup(tmp_path)
    transport = FakeTransport(by_key={(SPEC_MODEL, 0): LEAKY,
                                      (SPEC_MODEL, 1): GOOD})
    res = generate_spec(intake, cand, transport)
    assert res.rejected is None and res.regen_count == 1


def test_unmapped_tests_rejected_underspecified(tmp_path: Path):
    intake, cand = _setup(tmp_path)
    transport = FakeTransport(default=PARTIAL)
    res = generate_spec(intake, cand, transport)
    assert res.rejected == "UNDERSPECIFIED"
