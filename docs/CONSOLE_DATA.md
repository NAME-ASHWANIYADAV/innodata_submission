# Console data dictionary

**The contract for every page.** Only these fields exist. A field not listed
here does not exist — do not render it, do not invent a placeholder for it,
do not add a column the API cannot fill. Where the data is thinner than a
page would like, say so in an empty state rather than fabricating.

Served by `gauntlet/console/api.py` (local, read+write) and
`deploy/innoforge_backend/server.py` (cloud, read-only — identical reads).

---

## `GET /api/overview`
```
version            str                 console version
tagline            str
stats              {claim_name: value} from claims.yaml
repos              [{name, path}]
funnel             [{code, count}]     reason-code distribution, desc
certified          [{id, engine, band|null, p2p, mutation_rate|null, created_at}]
recent             [ledger row]        last 12, newest first
```

## `GET /api/pipeline`
```
queues.candidates  [{id, engine, loc, f2p, p2p}]      convicted, not yet forged
queues.certified   [{id, engine, band|null, p2p, gates_clean: bool,
                     reasons: [str], created_at}]
queues.rejected    [{id, repo, engine, reason, created_at}]
```
`band` is a calibrated difficulty band like `"0-32%"`, or null when not
calibrated. `reasons` are ReasonCode strings; empty when `gates_clean`.

## `GET /api/ledger`
```
rows      [ledger row]  newest first, the WHOLE ledger
total     int
accepted  int
taxonomy  [{code, count}]  desc
```
**Ledger row** (`ledger.csv` columns, all strings):
```
candidate_id  repo  engine  stage_died  reason_code
accepted      "0"|"1"
nearest_dup   cost_usd  wall_seconds  created_at (ISO)
```

## `GET /api/claims`
```
rows            [{name, value, recomputed, status}]
status          "match" | "mismatch" | "unaudited" | "unclaimed"
summary         {status: count}
audited         bool          false if the recomputation could not run
source          "claims.yaml"
recomputed_from "ledger.csv + graderside/*/certificate.json"
verify_cmd      "python verify_claims.py"
```
There is **no** per-claim confidence, no owning candidate, no engine. A claim
is a headline number plus its recomputation. Do not add those columns.

## `GET /api/jobs`
```
jobs         [{id, kind, status, writer, returncode|null,
               started_at: epoch float, ended_at: epoch float|null, cmd}]
writer_busy  bool
repos        [name]
read_only    true   ONLY on the cloud deployment
```
`status` ∈ `queued | running | succeeded | failed | cancelled`.
`kind` ∈ `intake | mine | forge | calibrate | gym | verify | regauntlet`.
Duration is `ended_at - started_at` (both epoch seconds); null end = still
running. There is no repo/task/engine field — when a run names one it is in
`cmd` (`--repo <path>`, `--task <id>`), which may be parsed, never guessed.

`GET /api/jobs/<id>?offset=<n>` → `{job, log: str, offset: int}` (incremental)
`POST /api/jobs {kind, params}` → launches; 403 on the read-only deployment
`POST /api/jobs/<id>/cancel`

## `GET /api/task/<id>`
```
id, verdict "CERTIFIED"|"REJECTED", reasons [str]
certificate   the full certificate object
gates         [{name, value, threshold, passed: bool, note}]
stages        [{label, state: "done"|"skipped"}]
files         [str]   viewable artifact names
replay_cmd    str
```

## `GET /api/task/<id>/evidence`
```
probes       [{name, caught, ...}] | null
mutation     object | null
determinism  [{run, collected, passed, failed, errors, skipped, clean}]
rollouts     [{file, model, temperature, sample_idx, status,
               f2p_passed, f2p_total, p2p_clean, cached, completion_chars}]
req_map      object | null
history      [ledger row]   this candidate's rows
```
`GET /api/task/<id>/file?name=` → `{name, content}`
`GET /api/task/<id>/rollout?name=` → the full rollout record

## `GET /api/repo/<name>`
```
name, config_path
profiles   [{commit_sha, image_digest, python_version, test_count,
             quarantined_flakes, low_yield, created_at}]
mines      [{run, excision, pr_mirror, candidates:[{id,engine,loc,f2p,p2p}]}]
certified  [task_id]
```
A repository has **no** status or health field of its own. Its state is
derived: profiled (`profiles` non-empty), mined (`mines` non-empty),
producing (`certified` non-empty). There is no add/connect endpoint — do not
build one.

## `GET /api/budgets`
```
ceilings        {max_usd_per_run, max_calls_per_run, ...}
target_models   [str]
cleanroom_model str
measured        {llm_usd_certified, total_usd_certified,
                 ledger_usd_all_candidates, completions_cached}
```

## `GET /api/config`
```
thresholds {path, data}   config/thresholds.yaml
models     {path, data}   config/models.yaml
features   {path, data}   config/features.yaml
```
`data` is the parsed YAML: nested maps of scalars and lists. **Read-only** —
there is no write endpoint. Do not render editable inputs or a Save button.

## `GET /api/activity`
`{days: {"YYYY-MM-DD": count}}` — convictions per day, from the ledger.

## `GET /api/doc?name=submission|readme|architecture`
`{name, path, content}` — markdown.
