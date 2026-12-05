# GAUNTLET v2.0 — Coding Task Factory

> **We don't generate benchmarks. We convict them.**
> Innodata AI Hackathon 2026 · Track 1 · Team GreenByte.
> Fixed submission headings below; strategy dossier in
> `INNODATA_TRACK1_CHAMPIONSHIP_DOSSIER.md`; selection record in
> `docs/FINAL_FIVE.md`; round-by-round engineering log in
> `runs/cleanroom/click-cf19179e8e/NOTES.md`.

## Problem statement

Using the supplied working software repository and task interface, build one reusable
strategy for generating realistic feature-development tasks suitable for evaluating AI
coding systems — tasks that are clear, solvable, reliably testable, and that frontier
models cannot shortcut.

## The product

Five feature-development tasks on **pallets/click @ 8.5.1**
(`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` — the peeled release tag), every one an
**invented feature that never existed upstream**, packaged as real **Harbor 0.25**
tasks and validated with the judges' own tooling before submission:

| Task | Feature | LOC | Blind F2P | Mutation kill | Harbor matrix |
|------|---------|----:|----------:|--------------:|---------------|
| click-clr-012 | `parse_duration("1h30m")` → seconds | 92 | 10 | 0.84 (25 mutants) | lint 0 · nop 0.0 · oracle 1.0 |
| click-clr-018 | `parse_envvar_mapping()` declaration parser | 86 | 10 | 0.80 | lint 0 · nop 0.0 · oracle 1.0 |
| click-clr-017 | `redact_mapping()` sensitive-key masking | 50 | 8 | 1.00 | lint 0 · nop 0.0 · oracle 1.0 |
| click-clr-005 | `redact()` pattern masking in text | 32 | 9 | 0.78 | lint 0 · nop 0.0 · oracle 1.0 |
| click-clr-007 | `quote_command()` shell-safe display | 32 | 8 | 1.00 | lint 0 · nop 0.0 · oracle 1.0 |

Plus two fully-validated spares and two ledgered forge rejections —
`docs/FINAL_FIVE.md` records the selection criteria and the complete evidence table.
Portfolio distinctness: max pairwise Jaccard **0.125** (ceiling 0.30).

**Judge verification, three commands per task** (Docker + `pip install "harbor==0.25.*"`):

```
harbor lint tasks/click-clr-012
harbor run -p tasks/click-clr-012 -a nop    -k 1 -o out/nop    -y   # reward 0.0
harbor run -p tasks/click-clr-012 -a oracle -k 1 -o out/oracle -y   # reward 1.0
```

Offline re-verification of any certificate from the content-addressed completion
cache, no network, no key: `make regauntlet TASK=click-clr-012`.

## How the pipeline works

Seven stages, cost-ascending (free deterministic gates first, LLM calls last). Every
stage speaks the type-locked contracts in `gauntlet/schemas.py`; every accept/reject
is a deterministic gate in `gauntlet/gates.py`; every candidate's fate lands in
`ledger.csv` with a machine-readable reason code.

| Stage | What | Status on click |
|---|---|---|
| S0 intake | Per-commit profiling: triple shuffled flake census, quarantine, collected-count manifest | **33,459 tests profiled, 0 failures, 3 seeds; 1,103 quarantined** |
| S1 sourcing | Three engines emit one `TaskCandidate` schema. **Engine C cleanroom is the submission engine**: three isolated LLM roles (spec author / implementer / test author), hash-manifested prompts, per-candidate deterministic territories, blind cross-validation conviction (COUNT → GREEN → GUARDS → RED) | **9 accepted across rounds 10–12** (0% → 67% acceptance as the protocol hardened) |
| S2 floor | A do-nothing submission must score exactly 0 | **working, enforced per task** |
| S3 spec | Instruction authored from behavior; leakage linter (n-gram vs gold patch, declared interfaces exempt), requirement↔test alignment | **working, live** — rejections ledgered (LEAKY_SPEC) |
| S4 gym | Grading-integrity probes (test-edit, degenerate-impl, output-forge, reporter-patch) + gold positive control + **diff-scoped mutation chair** | **working** — kill rates 0.78–1.00 on the five |
| S5 calibration | Multi-model rollouts, Wilson banding, pre-registered policy (`config/calibration.yaml`, frozen 2026-11-28), content-addressed cache, strict offline replay | **live** on free-tier models at $0.00 actual |
| S6 package | **Harbor 0.25 schema-1.4 emitter**; isolated verifier (the agent's work crosses as a collected git diff into a fresh container); exact-P2P regression filter; container-quarantine loop; SHA-256-manifested signed certificate; **Chair H** records the official lint + nop/oracle matrix into every certificate; distinctness matrix | **working** — 7/7 forged tasks matrix-perfect |

Run them: `make demo` · `make regauntlet TASK=<id>` · `make selftest` · `make verify` ·
`gauntlet console` (the INNOFORGE workspace) · end-to-end:
`gauntlet forge --repo config/repos/click.repo.yaml --task <id> --spec-mode llm --calibrate`.

## The console — INNOFORGE

`gauntlet console` (or `make console`) serves **INNOFORGE** at 127.0.0.1:8787 — the
factory's operational workspace. Nine views, every number read from signed run
artifacts, zero frontend dependencies, works with Wi-Fi off: workspace stats,
pipeline lifecycle, certificate-as-document task pages (gate checklists, mutant
audits, determinism matrices, rollout transcripts), run launcher with budget meters,
claims re-audit, and the live config surface.

## Reported folders

- `tasks/<id>/` — Harbor 0.25 packages (instruction.md, task.toml, environment/,
  solution/, tests/ with the exact-P2P regression filter)
- `graderside/<id>/` — hidden test split + `certificate.json` (never enters any agent image)
- `runs/portfolio/` — distinctness reports; `runs/harbor/` — official matrix artifacts
- `runs/cleanroom/.../ledger.csv` + `NOTES.md` — every conviction attempt, taxonomy-coded,
  and the engineering log of every failure class met on the way
- `claims.yaml` — the only numbers slides may quote; recomputed by `python verify_claims.py`

## Final results

All quotable numbers are audited (`verify_claims.py` → **ALL CLAIMS MATCH**) and live
in `claims.yaml` + `docs/FINAL_FIVE.md`. Headlines: 5 submitted tasks (7 finishers,
9 accepted candidates), 43 blind fail-to-pass tests, 48 executable mutants, 150/150
determinism runs, 5/5 perfect official matrices, max pairwise similarity 0.125,
**$0.00 actual LLM spend** (free-tier, every call ledgered, hard $10/60-call ceilings).

## Key findings

1. **Blind agreement is the quality bar that matters.** Tests written from the spec
   alone, passing an implementation their author never saw, reject most candidates —
   and what survives is well-specified by construction. Acceptance converged 0% → 67%
   across 12 rounds purely through protocol fixes, each falsified by a real run
   (`NOTES.md` has the full arc: spec convergence, fence-free extraction, timing
   features, verifier isolation, container-vs-host flakes).
2. **The judge's environment is part of the task.** 24 upstream tests pass on the
   host but fail in the slim container (pagers, ttys); grading must run exactly the
   pass-to-pass list, and container-quarantine must be harvested from real matrix
   runs, not assumed.
3. **Validation tooling lies politely.** A zero exit code from a grading CLI proves
   nothing; only the reward artifact does. Our Chair H reads rewards, never exit codes.

## Hand check

Instructions and packages were human-reviewed by the team; an independent
non-pipeline review protocol is disclosed as **not performed** within the hackathon
window. `manual_interventions` remains a **measured 0** (summed from certificates,
re-verified by the auditor) — review is not intervention.

## Run in Docker

The grading path *is* Docker: environment images are built from commit-pinned
`git fetch --depth 1` (retrying), and the official matrix runs in containers via
Harbor 0.25. The factory itself runs natively: `uv sync --extra dev && make selftest`.

## Reused components

Declared per the official reuse-with-disclosure rule: **Harbor 0.25** (official task
format, lint, and run matrix); FeatureBench excision recipe (arXiv 2602.10975);
SWE-smith PR-mirror strategy (arXiv 2504.21798); EvalPlus differential-oracle recipe
(arXiv 2305.01210); SWE-bench F2P/P2P grammar; METR ordering check; BIG-bench canary
string; pytest/coverage/pytest-xdist/pytest-timeout toolchain; OpenRouter free-tier
models for cleanroom roles and calibration. Everything else is original work.

## Manual interventions

**0** — a *measured counter*, not a promise: summed from every certificate's
`provenance.manual_interventions` and re-verified by `python verify_claims.py`.

## Limitations

- Cleanroom roles ran on one free-tier model family; role-model diversity would
  strengthen the independence argument further (the isolation barrier, not model
  identity, carries the guarantee today).
- Calibration bands come from free-tier models — honest for banding policy, weaker
  as a frontier-difficulty estimate; the paid NYC-proxy pair is a 2-minute config swap.
- Determinism bounds are honest, not absolute: N=30 licenses a ≤10% rule-of-three
  bound; the bound is printed, the word "deterministic" is not used.
- Excision and PR-mirror engines work but are not submission-eligible (their
  features exist upstream by construction); they remain in the repo as measured
  capabilities.
- Independent hand-check is disclosed as not performed (see Hand check).

## Slides

Built from `docs/GreenByte-deck-content.pdf`; every number traced to
`claims.yaml` → `verify_claims.py`.

## Team contributions

Filled by Team GreenByte before submission.
