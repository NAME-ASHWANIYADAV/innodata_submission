# GAUNTLET — Coding Task Factory (Track 1 submission)

> We don't trust generated tasks; we convict them.

GAUNTLET is a reusable pipeline that mines realistic feature-development tasks out
of an existing codebase, then forces every candidate through an adversarial
certification gauntlet before it may ship. The deliverable is not a pile of tasks:
it is a **certificate per task**, where every number was produced by execution in
that run — and can be reproduced offline from the SHA-256 manifest.

## The idea in one paragraph

Real merged code is the only oracle that never lies. Engine A excises a complete
feature from a pinned commit (the reversed removal diff becomes the gold patch;
the pre-excision tree is the reference), Engine B mirrors real feature commits
from git history (SWE-bench anatomy: gold patch / test patch split), and Engine C
(flagged) runs three isolated LLM roles for starter repos. Every candidate then
faces the same conviction pipeline: execution-derived fail-to-pass labels, a
hidden/visible test split, four executable shortcut probes (test-tamperer,
hardcoder, output-forger, reporter-poisoner) that each plant a known cheat the
harness must catch, diff-scoped AST mutation with an executable-equivalence
denominator, N=30 shuffled-seed determinism runs, live multi-model difficulty
calibration with a false-signal taxonomy, and a pristine-environment regrade that
never trusts a submission's own output. Accept/reject is a deterministic gate
evaluator over typed certificate blocks; every fate lands in a ledger.

## What is in this pack

| Path | What it proves |
|---|---|
| `gauntlet/` + `tests/` | The pipeline, 95 passing tests (15+ planted-defect self-tests: the suite plants leaky specs, silent deselection, forged output, flaky runs — and asserts the gates catch them) |
| `tasks/<id>/`, `graderside/<id>/` | Sample outputs: agent-visible task packages + grader-side hidden splits and certificates |
| `claims.yaml` + `verify_claims.py` | Validation evidence: the only numbers we quote, recomputed from artifacts by `python verify_claims.py` — never typed |
| `runs/` | The raw evidence: mine summaries, gym junit, mutation audits, calibration trajectories, the content-addressed completion cache that replays the LLM runs offline |
| `docs/ARCHITECTURE_V1_1.md` | Engineering decisions, measured dry-run history, live-LLM loop notes |
| `INNODATA_TRACK1_CHAMPIONSHIP_DOSSIER.md` | Research dossier (landscape, failure-mode taxonomy, design rationale) |

## Quickstart (fresh machine)

```
uv sync --extra dev          # Python 3.12+, no other prerequisites
uv run pytest -q             # 95 tests, includes planted-defect self-tests
uv run python verify_claims.py           # recompute + audit every quoted number
uv run gauntlet regauntlet --task cachetools-exc-003   # offline replay: manifest + gates
uv run gauntlet console      # the operational workspace at 127.0.0.1:8787
```

Live runs (optional): put `OPENROUTER_API_KEY=...` in `.env`, then
`uv run gauntlet forge --repo config/repos/cachetools.repo.yaml --task <id>
--spec-mode llm --calibrate`. Without a key, everything replays from the committed
completion cache (`--replay`), Wi-Fi off.

## Measured results (audited by `verify_claims.py`)

On cachetools @ `c5de5137` (public dry-run stand-in; one config file re-targets
the pipeline to any supplied repo):

- **Yield:** 62 coverage clusters → 8 attempted → **6 verified excision tasks**;
  plus 300 commits scanned → 4 feature commits → **1 verified PR-mirror task**.
  Identical results local and in `--network=none` Docker (image digest pinned in
  every certificate).
- **Certificates:** 3 on disk, 3/3 passing every gate. Headliner
  `cachetools-exc-001`: 48 LOC excised, 38 fail-to-pass / 438 pass-to-pass tests,
  31/31 oracle runs, all 4 shortcut probes caught, mutation 12/16 = 75% killed
  (executable denominator, survivors audited), 30/30 shuffled determinism runs,
  suite wall 4s.
- **Live LLM loop at $0.00:** spec authored by a free-tier frontier model
  (leakage 0, requirement↔test alignment 23/23 visible + 15/15 hidden, zero
  retries) and a 2-model live calibration — 8 graded rollouts, 0 infra failures,
  0 passes → difficulty band 0–32%. A real upstream rate-limit event was
  auto-classified `infra_failure` and excluded from pass@k by the false-signal
  taxonomy. The identical calibration replays offline from the cache under a
  bogus key.
- **Honesty counters:** manual_interventions = 0 (a measured sum over
  certificates, not a promise); shortcut probes caught 100%; acceptance rate
  0.714 across all convicted candidates; mean cost per accepted task $0.37.

## How this maps to the judging criteria

- **Working implementation (25%).** One command end-to-end
  (`gauntlet forge … --spec-mode llm --calibrate`), a second for the workspace
  (`gauntlet console`) that launches real runs with live logs. 95/95 tests.
- **Accuracy & validation (25%).** Execution decides everything: F2P labels are
  derived by running tests, graded tests are restored from a manifest before
  regrading, junit is parsed (exit codes never trusted), and the claims audit
  recomputes every number. The planted-defect suite proves the gates catch
  cheats, not just pass friendly inputs.
- **Meaningful variation (20%).** Tasks come from different engines, modules and
  archetypes (decorator family, mapping protocol, cross-module PR mirror);
  anti-chaining clustering (IDF rarity filter) prevents near-duplicate tasks, and
  difficulty is measured into bands, not asserted.
- **Originality & engineering (15%).** The certificate-as-product framing:
  shortcut probes with a gold positive control, executable mutation denominators,
  false-signal rollout taxonomy, single-writer operational console, offline
  replay as a first-class mode. Reuse is disclosed (FeatureBench excision spine,
  SWE-smith PR-mirror, EvalPlus differential oracles, SWE-bench grammar).
- **Practical impact & clarity (15%).** This is a buyer's pipeline: what ships is
  what a benchmark vendor needs to defend — provenance, catch rates, difficulty
  bands, replayability — visible in a workspace a non-engineer can read.

## Limitations (disclosed, not hidden)

Excision yield depends on host-repo test quality (Engine C covers starter repos;
its barriers decorrelate workflows, not pretraining). Determinism bounds are
rule-of-three disclosures (N=30 → ≤10%), not absolutes. Fuzz-based equivalence is
budgeted; survivors are excluded and counted. The Harbor-shaped emitter is the
single re-target point for whatever interface the organizers supply. Tier-2
components (Chair W/R witnesses, S5 probes, Engine C live roles) ship
feature-flagged and are disclosed as dormant where unfinished.
