"""Console JobManager: lifecycle, logs, whitelist, single-writer lock, cancel."""

import time
from pathlib import Path

import pytest

from gauntlet.console.jobs import JobManager


def _wait(m: JobManager, jid: str, timeout: float = 20.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = m.get(jid)
        assert j is not None
        if j.status in ("succeeded", "failed", "cancelled"):
            return j
        time.sleep(0.05)
    raise AssertionError("job never finished")


def test_stub_job_lifecycle_and_log(tmp_path: Path):
    m = JobManager(tmp_path)
    jid = m.launch("_stub", {"code": "print('hello console')"})
    j = _wait(m, jid)
    assert j.status == "succeeded" and j.returncode == 0
    text, end = m.log_chunk(jid, 0)
    assert "hello console" in text and end >= len("hello console")
    # incremental read from the end yields nothing new
    tail, end2 = m.log_chunk(jid, end)
    assert tail == "" and end2 == end


def test_unknown_kind_and_bad_params_rejected(tmp_path: Path):
    m = JobManager(tmp_path)
    for kind, params in [
        ("rm -rf", {}),
        ("forge", {"task": "../evil", "repo": "cachetools"}),
        ("forge", {"task": "ok-task", "repo": "not-a-repo"}),
        ("forge", {"task": "ok-task", "repo": "cachetools", "spec_mode": "evil"}),
    ]:
        with pytest.raises(ValueError):
            m.launch(kind, params)


def test_failed_job_reports_failed(tmp_path: Path):
    m = JobManager(tmp_path)
    jid = m.launch("_stub", {"code": "import sys; sys.exit(3)"})
    j = _wait(m, jid)
    assert j.status == "failed" and j.returncode == 3


def test_writer_lock_excludes_second_writer(tmp_path: Path):
    m = JobManager(tmp_path)
    a = m.launch("_stub_writer", {"code": "import time; time.sleep(30)"})
    assert m.writer_busy()
    with pytest.raises(ValueError):
        m.launch("_stub_writer", {"code": "print('no')"})
    # read-only jobs are not blocked by the writer lock
    b = m.launch("_stub", {"code": "print('reader ok')"})
    assert _wait(m, b).status == "succeeded"
    assert m.cancel(a) is True
    j = _wait(m, a)
    assert j.status == "cancelled"
    assert not m.writer_busy()


def test_hidden_stub_kinds_not_listed(tmp_path: Path):
    m = JobManager(tmp_path)
    jid = m.launch("_stub", {"code": "print('x')"})
    _wait(m, jid)
    assert all(not j.kind.startswith("_") for j in m.list())


def test_history_survives_restart(tmp_path: Path):
    m1 = JobManager(tmp_path)
    jid = m1.launch("_stub_writer", {"code": "print('persisted')"})
    _wait(m1, jid)
    # a second manager over the same root sees the finished job as history
    m2 = JobManager(tmp_path)
    j = m2.get(jid)
    assert j is not None and j.status == "succeeded"
    text, _ = m2.log_chunk(jid, 0)
    assert "persisted" in text


def test_running_job_marked_interrupted_after_crash(tmp_path: Path):
    import json as _json
    m1 = JobManager(tmp_path)
    jid = m1.launch("_stub_writer", {"code": "import time; time.sleep(30)"})
    # simulate a server crash: force the on-disk status back to running
    idx = tmp_path / "runs" / "console" / "jobs" / "index.json"
    rows = _json.loads(idx.read_text(encoding="utf-8"))
    assert rows and rows[0]["status"] in ("queued", "running")
    m1.cancel(jid)
    idx.write_text(_json.dumps(rows), encoding="utf-8")
    m2 = JobManager(tmp_path)
    assert m2.get(jid).status == "interrupted"
    assert not m2.writer_busy(), "interrupted history must not hold the writer lock"
