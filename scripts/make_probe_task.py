"""Build a synthetic cleanroom-SHAPED probe task and (optionally) run the
official harbor matrix on it.

Purpose: validate the Harbor package template against the judges' exact
semantics with zero LLM calls. The probe feature is a brand-new module that
does not exist upstream, so the matrix must produce the true signature:

    nop    -> reward 0.0  (feature absent: feature tests fail, suite green)
    oracle -> reward 1.0  (patch applies the module: everything passes)

Any other outcome is a template bug. The package is emitted under
runs/harbor/probe/ (never tasks/ - it is not a product task and carries no
certificate).

Usage:  .venv/Scripts/python.exe scripts/make_probe_task.py [--run-matrix]
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gauntlet.s1_sourcing.engine_c_cleanroom import new_file_diff
from gauntlet.s6_package import emit_format
from gauntlet.schemas import TaskCandidate

MODULE_SRC = '''"""Probe feature: tiny public helpers (template-validation only)."""


def probe_add(a, b):
    """Return the sum of two values."""
    return a + b


def probe_join(parts, sep="-"):
    """Join string parts with a separator."""
    return sep.join(str(p) for p in parts)
'''

TEST_SRC = '''"""Feature tests for the probe module (verifier-side)."""
from cachetools.probeutil import probe_add, probe_join


def test_probe_add():
    assert probe_add(2, 3) == 5


def test_probe_join():
    assert probe_join(["a", "b", "c"]) == "a-b-c"


def test_probe_join_sep():
    assert probe_join([1, 2], sep="+") == "1+2"
'''

P2P_SAMPLE = [
    "tests/test_lru.py::LRUCacheTest::test_lru",
    "tests/test_ttl.py::TTLCacheTest::test_ttl",
]


def main() -> int:
    # Base repo/commit come from a REAL mined candidate - never hand-typed.
    # (A hand-typed sha in an earlier version of this script had a fabricated
    # tail and cost a full matrix cycle: 'not our ref' at clone time.)
    import json
    real = json.loads((ROOT / "runs" / "mine" / "cachetools-c5de513715" /
                       "candidates" / "cachetools-exc-003.json")
                      .read_text(encoding="utf-8"))
    cand = TaskCandidate(
        id="probe-shared-verifier",
        repo_url=real["repo_url"],
        base_commit=real["base_commit"],
        engine="cleanroom",
        archetype="local",
        gold_patch=new_file_diff("src/cachetools/probeutil.py", MODULE_SRC),
        test_patch=new_file_diff("tests/test_probeutil_feature.py", TEST_SRC),
        f2p_tests=[
            "tests/test_probeutil_feature.py::test_probe_add",
            "tests/test_probeutil_feature.py::test_probe_join",
            "tests/test_probeutil_feature.py::test_probe_join_sep",
        ],
        p2p_count=len(P2P_SAMPLE),
    )
    out_root = ROOT / "runs" / "harbor" / "probe"
    task_dir = emit_format.emit(
        cand, out_root,
        instruction_md=("# Add the probe utilities\n\nCreate a public module "
                        "`cachetools.probeutil` with `probe_add(a, b)` returning "
                        "the sum and `probe_join(parts, sep='-')` joining parts.\n"),
        feature_tests={"tests/test_probeutil_feature.py": TEST_SRC},
        f2p_ids=[f"/tests/{t}" for t in cand.f2p_tests],
        p2p_ids=[f"/tests/{t}" for t in P2P_SAMPLE],
        band="unmeasured", license_id="MIT",
        description="synthetic template-validation probe",
    )
    print(f"probe task: {task_dir}")

    if "--run-matrix" not in sys.argv:
        return 0

    harbor = ROOT / ".venv-harbor" / "Scripts" / "harbor.exe"
    lint = subprocess.run([str(harbor), "lint", str(task_dir)], check=False,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    print(f"lint exit={lint.returncode}")
    if lint.returncode != 0:
        print(lint.stdout + lint.stderr)
        return 1

    rewards: dict[str, float | None] = {}
    for agent in ("nop", "oracle"):
        out = ROOT / "runs" / "harbor" / f"probe-{agent}"
        proc = subprocess.run(
            [str(harbor), "run", "-p", str(task_dir), "-a", agent, "-k", "1",
             "-o", str(out), "--no-delete", "-y"], check=False,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=2400)
        vals = [float(p.read_text().strip())
                for p in sorted(out.rglob("reward.txt")) if p.is_file()]
        rewards[agent] = vals[-1] if vals else None
        print(f"{agent}: reward={rewards[agent]} (cli exit {proc.returncode})")

    ok = rewards.get("nop") == 0.0 and rewards.get("oracle") == 1.0
    print("MATRIX " + ("PASS: nop=0.0 oracle=1.0 - template is judge-conformant"
                       if ok else f"FAIL: {rewards}"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
