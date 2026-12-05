"""Autonomous loop resume across OpenRouter free-tier quota exhaustion.

Polls every 5 minutes: reads ALL OPENROUTER_API_KEY* entries from .env (the
user may add fallback keys from other accounts at any moment), probes each in
order, and the first key with available quota launches the cleanroom round
with every key exported (the transport's own rotation handles mid-round caps).
Exits with the round's return code, or 2 after 24h without quota.

Usage: python scripts/quota_waiter.py [n_candidates]

Key values are read from .env and placed in the child's environment only;
they are never printed or logged.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "runs" / "cleanroom" / "waiter.log"
PROBE_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
POLL_S = 300
GIVE_UP_S = 24 * 3600


def log(msg: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"[{stamp}] {msg}\n")


def read_keys() -> dict[str, str]:
    """All OPENROUTER_API_KEY* entries from .env, in rotation order."""
    entries: dict[str, str] = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("OPENROUTER_API_KEY") and "=" in line:
            name, _, value = line.partition("=")
            if value.strip():
                entries[name.strip()] = value.strip()
    names = ["OPENROUTER_API_KEY"] + [f"OPENROUTER_API_KEY_{i}" for i in range(2, 10)]
    return {n: entries[n] for n in names if n in entries}


def probe(key: str) -> str:
    """'ok' | 'capped' | 'error' for one key, costing at most one request."""
    body = json.dumps({
        "model": PROBE_MODEL,
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 4,
    }).encode()
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer " + key,
                 "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            payload = r.read().decode("utf-8", "replace")
            if '"error"' in payload[:200]:
                return "capped" if "free-models-per-day" in payload else "error"
            return "ok"
    except urllib.error.HTTPError as err:
        try:
            text = err.read().decode("utf-8", "replace")
        except Exception:  # noqa: BLE001 - a poll must survive any transport error
            text = ""
        return "capped" if "free-models-per-day" in text else "error"
    except (urllib.error.URLError, OSError):
        return "error"


def main() -> int:
    n = sys.argv[1] if len(sys.argv) > 1 else "12"
    start = time.time()
    log(f"waiter up (poll {POLL_S}s): waiting for quota on any .env key")
    last_shape = ""
    while time.time() - start < GIVE_UP_S:
        keys = read_keys()
        shape = "+".join(keys)                     # names only, never values
        if shape != last_shape:
            log(f"keys on file: {len(keys)} ({shape})")
            last_shape = shape
        for pos, (name, key) in enumerate(keys.items(), start=1):
            state = probe(key)
            if state == "ok":
                log(f"quota available on key #{pos} ({name}) - launching round")
                py = ROOT / ".venv" / "Scripts" / "python.exe"
                cmd = [str(py), "-m", "gauntlet.cli", "cleanroom",
                       "--repo", str(ROOT / "config" / "repos" / "click.repo.yaml"),
                       "--n", n]
                env = dict(os.environ)
                env.update(keys)                   # transport rotates as needed
                log(f"launching round: cleanroom --n {n}")
                proc = subprocess.run(cmd, cwd=str(ROOT), env=env,
                                      capture_output=True, encoding="utf-8",
                                      errors="replace", check=False)
                log(f"round exited {proc.returncode}")
                (ROOT / "runs" / "cleanroom" / "waiter-round.out").write_text(
                    (proc.stdout or "") + "\n--- stderr ---\n" + (proc.stderr or ""),
                    encoding="utf-8")
                return proc.returncode
            log(f"key #{pos} ({name}): {state}")
        time.sleep(POLL_S)
    log("24h without quota on any key; giving up")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
