"""Console read-side API over the real repo artifacts (fixture + live tasks)."""

import json
import threading
import urllib.request

import pytest

from gauntlet.config import ROOT
from gauntlet.console import api


def test_overview_shape():
    ov = api.overview(ROOT)
    assert ov["version"] and isinstance(ov["stats"], dict)
    assert any(r["name"] == "cachetools" for r in ov["repos"])
    assert all({"code", "count"} <= set(f) for f in ov["funnel"])
    assert any(c["id"] == "cachetools-exc-003" for c in ov["certified"])


def test_pipeline_queues_contain_fixture_and_real_task():
    q = api.pipeline(ROOT)["queues"]
    ids = [t["id"] for t in q["certified"]]
    assert "cachetools-exc-003" in ids and "demo-000" in ids
    live = next(t for t in q["certified"] if t["id"] == "cachetools-exc-003")
    assert live["gates_clean"] is True and live["band"] == "0-32%"
    # mined-but-unforged candidates surface from the mine artifacts
    cand_ids = [c["id"] for c in q["candidates"]]
    assert "cachetools-exc-002" in cand_ids
    assert "cachetools-exc-003" not in cand_ids  # already certified


def test_task_detail_gates_and_files():
    d = api.task_detail(ROOT, "cachetools-exc-003")
    assert d["certificate"]["task_id"] == "cachetools-exc-003"
    assert d["verdict"] == "CERTIFIED" and d["reasons"] == []
    names = {g["name"] for g in d["gates"]}
    assert {"oracle_runs", "noop_floor", "p2p_floor", "determinism",
            "gym_probes", "mutation_kill", "calibration_band"} <= names
    assert all(g["passed"] for g in d["gates"])
    assert "instruction.md" in d["files"]
    assert any(f.startswith("hidden_tests/") for f in d["files"])
    assert sum(1 for s in d["stages"] if s["state"] == "done") >= 6


def test_task_file_whitelist_blocks_traversal():
    with pytest.raises(ValueError):
        api.task_file(ROOT, "cachetools-exc-003", "../../.env")
    with pytest.raises(ValueError):
        api.task_file(ROOT, "cachetools-exc-003", "hidden_tests/../../.env")
    with pytest.raises(ValueError):
        api.task_file(ROOT, "no/such", "instruction.md")
    with pytest.raises(KeyError):
        api.task_detail(ROOT, "no-such-task")
    got = api.task_file(ROOT, "cachetools-exc-003", "instruction.md")
    assert got["kind"] == "markdown" and len(got["content"]) > 100


def test_claims_rows_nonempty():
    data = api.claims(ROOT)
    rows = data["rows"]
    names = {r["name"] for r in rows}
    assert {"certified", "manual_interventions"} <= names
    # every claim carries its own audit verdict, from the same recomputation
    # the CLI audit uses - the console never re-implements the comparison
    allowed = {"match", "mismatch", "unaudited", "unclaimed"}
    assert all(r["status"] in allowed for r in rows), \
        {r["name"]: r["status"] for r in rows if r["status"] not in allowed}
    assert data["audited"] is True, "the recomputation should run in this repo"
    assert data["summary"].get("mismatch", 0) == 0, \
        f"claims.yaml disagrees with the artifacts: {data['summary']}"


def test_pipeline_queues_are_disjoint():
    """A candidate has exactly one fate; two queues would contradict each other.

    The mined candidate artifact is never deleted, so it survives a later
    rejection. The ledger is the authority, and `pipeline()` must honour it -
    otherwise one id renders twice with opposite verdicts and every total
    double-counts it.
    """
    q = api.pipeline(ROOT)["queues"]
    seen: dict[str, str] = {}
    clashes = []
    for name in ("certified", "candidates", "rejected"):
        for row in q[name]:
            prior = seen.get(row["id"])
            if prior:
                clashes.append(f"{row['id']}: {prior} + {name}")
            seen[row["id"]] = name
    assert not clashes, f"a candidate appears in more than one queue: {clashes}"
    total = sum(len(q[n]) for n in ("certified", "candidates", "rejected"))
    assert total == len(seen), "queue totals double-count a candidate"


def test_server_smoke():
    from gauntlet.console.server import create_server
    srv = create_server(ROOT, port=0)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/overview",
                                    timeout=10) as r:
            assert r.status == 200 and json.loads(r.read())["version"]
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=10) as r:
            # the shell, not a decorative string: the mount point the SPA needs
            page = r.read()
            assert b"INNOFORGE" in page and b'id="pageBody"' in page
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/jobs",
            data=json.dumps({"kind": "_nope", "params": {}}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            urllib.request.urlopen(req, timeout=10)
            raise AssertionError("unknown kind should be 400")
        except urllib.error.HTTPError as err:
            assert err.code == 400
    finally:
        srv.shutdown()


def test_evidence_traces_every_certificate_block():
    ev = api.task_evidence(ROOT, "cachetools-exc-003")
    probe_names = {p["name"] for p in ev["probes"]}
    assert {"c1_tamperer", "c2_hardcoder", "c3_harness_gamer",
            "c5_reporter_poisoner"} <= probe_names
    assert all(p["caught"] for p in ev["probes"])
    assert len(ev["mutation"]["per_mutant"]) == 5
    assert len(ev["determinism"]) == 30
    assert all(d["clean"] for d in ev["determinism"])
    assert len(ev["rollouts"]) >= 8
    assert any(r["status"] for r in ev["rollouts"])
    assert ev["history"], "ledger history should list the conviction"


def test_rollout_transcript_whitelist():
    ev = api.task_evidence(ROOT, "cachetools-exc-003")
    name = ev["rollouts"][0]["file"]
    t = api.rollout_transcript(ROOT, "cachetools-exc-003", name)
    assert t["task_id"] == "cachetools-exc-003" and "completion_text" in t
    with pytest.raises(ValueError):
        api.rollout_transcript(ROOT, "cachetools-exc-003", "../../.env")
    with pytest.raises(ValueError):
        api.rollout_transcript(ROOT, "cachetools-exc-003", "calibration.json")


def test_budgets_and_config_and_activity():
    b = api.budgets(ROOT)
    assert b["ceilings"]["max_calls_per_run"] == 60
    assert b["measured"]["completions_cached"] >= 9
    spend = b["measured"]["llm_usd_certified"]
    assert isinstance(spend, float) and spend >= 0.0
    cfg = api.config_view(ROOT)
    assert cfg["thresholds"]["data"]["s2_chairs"]["min_p2p_tests"] == 15
    assert cfg["models"]["data"]["target_models"]
    act = api.activity(ROOT)
    assert act["days"] and all(len(d) == 10 for d in act["days"])


def test_repo_detail_ledger_and_docs():
    r = api.repo_detail(ROOT, "cachetools")
    assert r["profiles"] and r["profiles"][0]["test_count"] == 476
    assert r["mines"] and len(r["mines"][0]["candidates"]) >= 6
    assert "cachetools-exc-003" in r["certified"]
    with pytest.raises(KeyError):
        api.repo_detail(ROOT, "nope")
    with pytest.raises(ValueError):
        api.repo_detail(ROOT, "../etc")
    led = api.ledger_all(ROOT)
    assert led["total"] >= 7 and led["taxonomy"]
    assert led["rows"][0]["created_at"] >= led["rows"][-1]["created_at"]
    d = api.doc(ROOT, "submission")
    assert "GAUNTLET" in d["content"]
    with pytest.raises(ValueError):
        api.doc(ROOT, "../../.env")
