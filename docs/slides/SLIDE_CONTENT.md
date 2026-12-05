# Deck material — Team GreenByte, Track 1

Everything below is traced to an artifact in this repository. No figure is
estimated; `python verify_claims.py` recomputes the headline numbers and
prints ALL CLAIMS MATCH.

---

## Slide — Architecture diagram of the proposed solution

**Image:** `docs/slides/architecture.svg` (vector; insert directly into
PowerPoint 2016+ or Canva — it scales without blurring).

**Slide title:** Architecture — a task is convicted, not generated

**One-line caption under the diagram:**
> Every arrow is an executed check. A candidate that fails any of the 13 gates
> is not quietly dropped — it is recorded in the ledger with the stage it died
> at and its reason code.

### Speaker notes (90 seconds)

1. **Input.** One compulsory repository, `pallets/click`, pinned to tag 8.5.1
   at a full 40-character commit. S0 profiles it before anything is mined:
   33,459 tests collected, 1,103 flaky tests quarantined, hermetic image
   digest recorded. We profile before we trust.
2. **Sourcing.** Three engines produce candidates. The submitted five come
   from **Engine C, the cleanroom**: three *isolated* LLM roles — Spec-Author,
   Implementer, Test-Author — with hash-manifested prompts. The Test-Author
   never sees the implementation, so when those tests pass we have blind
   cross-validation, not an author grading their own work.
3. **Conviction.** S2 proves the task fails honestly before it can pass: base
   red, gold green, a no-op scores exactly 0.0. S3 writes the spec from
   behaviour and a leakage linter proves 0 n-gram overlap with the gold patch.
   S4 plants four cheating bots and runs diff-scoped mutation. S5 runs live
   model rollouts to measure a difficulty band.
4. **Packaging.** S6 emits native Harbor 0.25.x — schema 1.4,
   `environment_mode = "separate"`, the agent's diff collected into a *fresh*
   verifier container so grading tests are never visible to the solver.
5. **Output.** Three things, not one: the task packages, a signed certificate
   per task, and the conviction ledger — including everything we rejected.

### If the diagram must be rebuilt by hand (Canva)

Four boxes left→right, one gate strip, three output boxes:

| Box | Heading | Key lines |
|---|---|---|
| 1 | SOURCE REPOSITORY | pallets/click · tag 8.5.1 · commit cf19179e…2b6fb1 · S0: 33,459 tests, 1,103 flakes quarantined |
| 2 | S1 · SOURCING ENGINES | A Excision · B PR-mirror · **C Cleanroom (submission engine)** — 3 isolated LLM roles |
| 3 | S2–S5 · CONVICTION | S2 Floor · S3 Spec (leakage 0) · S4 Gym + Mutation · S5 Calibration |
| 4 | S6 · PACKAGE | Harbor 0.25.x · schema 1.4 · separate verifier · 5 tasks, 43 blind F2P |
| strip | 13 DETERMINISTIC GATES | oracle_runs · noop_floor · stub_bot · p2p_floor · spec_leakage · spec_alignment · gym_probes · mutation_kill · determinism · timing_fairness · calibration_band · manual_interventions · harbor_matrix |
| out A | CERTIFICATE PER TASK | SHA-256 manifest · measured value vs threshold · offline replay |
| out B | CONVICTION LEDGER | 35 attempts · reason code · cost · nothing deleted |
| out C | CONSOLE (LIVE) | innoforgefrontend.vercel.app → Render read-only API |

Colours: background `#0B1220`, panels `#101B2B`, borders `#1D2B40`, accent
`#2583F5` / `#45A5FF`, pass `#25C58A`, reject `#F06464`.

---

## Slide — What we deliver

**Slide title:** Delivered — runnable, reproducible, and live

Five columns or five rows, each with the proof path. The point of this slide
is that every claim has a file behind it.

### 1 · Runnable source code
- One command runs the whole factory: `gauntlet forge --spec-mode llm --calibrate`
- 119 automated tests across 13 suites, green
- Self-contained submission pack: `dist/gauntlet-0.4.0-submission.zip`,
  verified by extracting into a clean directory and running the suite there
- Public repositories: frontend and backend both deployed from source

### 2 · Sample task packages
- **5 submitted tasks**, native Harbor 0.25.x, 12 files each
- 43 blind fail-to-pass tests · 292 LOC of reference implementation
- Max pairwise Jaccard overlap **0.125** against the 0.30 ceiling — five
  genuinely different behaviours, measured not asserted
- Path: `tasks/<id>/` — task.toml, instruction.md, environment/Dockerfile,
  tests/, solution/

| Task | Feature | Blind F2P | Mutation kill | Harbor matrix |
|---|---|---:|---:|---|
| click-clr-012 | `parse_duration("1h30m")` | 10 | 0.84 | lint 0 · nop 0.0 · oracle 1.0 |
| click-clr-018 | `parse_envvar_mapping()` | 10 | 0.80 | lint 0 · nop 0.0 · oracle 1.0 |
| click-clr-017 | `redact_mapping()` | 8 | 1.00 | lint 0 · nop 0.0 · oracle 1.0 |
| click-clr-005 | `redact()` | 9 | 0.78 | lint 0 · nop 0.0 · oracle 1.0 |
| click-clr-007 | `quote_command()` | 8 | 1.00 | lint 0 · nop 0.0 · oracle 1.0 |

### 3 · Validation test logs
- **543 JUnit XML files** and **644 JSON evidence records** under `runs/`
- 30 determinism runs per task — 150 across the five, all clean
- Official Harbor CLI run in Docker for every task:
  `runs/harbor/<task>/{lint.log, nop/, oracle/}`
- 48 executable mutants; survivors disclosed in the certificate, not hidden
- 4 cheat bots (tamperer, hardcoder, harness-gamer, reporter-poisoner) caught
  at a **100%** rate
- The conviction ledger ships too: 35 attempts, 77.1% acceptance, and the
  reason code for every rejection

### 4 · Technical documentation
- `docs/SUBMISSION.md` — compliance map: all 10 official requirements traced
  to the artifact that proves each one
- `docs/ARCHITECTURE_V1_1.md` — engineering addendum, stage by stage
- `docs/FINAL_FIVE.md` — why these five, by pre-stated selection criteria
- `docs/CONSOLE_DATA.md` — the API data contract
- `docs/DESIGN_SYSTEM.md`, `docs/UI_AUDIT.md` — the console's design record
- READMEs in both deployed repositories

### 5 · Live working prototype
- **Console:** https://innoforgefrontend.vercel.app
- **API:** Render, read-only over the artifact snapshot, with a keep-alive so
  it never cold-starts for a judge
- Eight sections: Workspace, Pipeline, Repositories, Runs, Claims, Ledger,
  Method, Settings
- The **Claims** page is the one to demo: every headline number sits beside
  its independent recomputation from `ledger.csv` and the certificates, with
  the verdict. The audit is the interface.

### The closing line for this slide

> Nothing on this slide is a claim. `python verify_claims.py` recomputes every
> number from the artifacts and exits non-zero if any of them disagree.
