"""Multi-key fallback in OpenRouterTransport.

The per-DAY free-tier 429 must rotate to the next key immediately (no backoff,
no attempt consumed); transient 429s must back off on the SAME key; when every
key is capped the error must say so with an ETA. Key values never appear in
logs or errors.
"""
from __future__ import annotations

import io
import json
import time
import urllib.error
import urllib.request
from email.message import Message

import pytest

from gauntlet.s5_calibration.transport import OpenRouterTransport, TransportError

DAILY_CAP_BODY = json.dumps({
    "error": {
        "message": ("Rate limit exceeded: free-models-per-day. "
                    "Add 10 credits to unlock 1000 free model requests per day"),
        "code": 429,
        "metadata": {"headers": {
            "X-RateLimit-Limit": "50",
            "X-RateLimit-Remaining": "0",
            "X-RateLimit-Reset": str(int((time.time() + 3600) * 1000)),
        }},
    }
}).encode()

OK_BODY = json.dumps({
    "choices": [{"message": {"content": "READY"}}],
    "usage": {"prompt_tokens": 5, "completion_tokens": 2},
}).encode()


class _Resp:
    def __init__(self, body: bytes):
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _http_error(code: int, body: bytes, retry_after: str | None = None):
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    return urllib.error.HTTPError("https://openrouter.ai", code, "err",
                                  headers, io.BytesIO(body))


def _drive(monkeypatch, outcomes):
    """Patch urlopen to pop scripted outcomes; record each request's auth key."""
    seen_keys: list[str] = []

    def fake_urlopen(req, timeout=0):
        seen_keys.append(req.headers.get("Authorization", ""))
        out = outcomes.pop(0)
        if isinstance(out, Exception):
            raise out
        return _Resp(out)

    sleeps: list[float] = []
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(time, "sleep", lambda s: sleeps.append(s))
    return seen_keys, sleeps


def _two_key_transport(monkeypatch) -> OpenRouterTransport:
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-first")
    monkeypatch.setenv("OPENROUTER_API_KEY_2", "sk-second")
    for i in range(3, 10):
        monkeypatch.delenv(f"OPENROUTER_API_KEY_{i}", raising=False)
    # Isolate from the developer's real .env: the production fallback fills
    # names the environment lacks, which would add real keys to this test.
    import gauntlet.s5_calibration.transport as tmod
    monkeypatch.setattr(tmod, "_env_file_keys", dict)
    return OpenRouterTransport()


def test_daily_cap_rotates_key_without_sleep_or_attempt(monkeypatch):
    t = _two_key_transport(monkeypatch)
    assert t.api_keys == ["sk-first", "sk-second"]
    seen, sleeps = _drive(monkeypatch, [
        _http_error(429, DAILY_CAP_BODY),   # key 1: per-day cap
        OK_BODY,                            # key 2: success
    ])
    got = t.complete("m", "p", 0.7, 1)
    assert got.text == "READY"
    assert seen == ["Bearer sk-first", "Bearer sk-second"]
    assert sleeps == []                     # rotation is immediate
    # later calls start on the surviving key
    seen2, _ = _drive(monkeypatch, [OK_BODY])
    t.complete("m", "p2", 0.7, 2)
    assert seen2 == ["Bearer sk-second"]


def test_all_keys_daily_capped_raises_with_eta(monkeypatch):
    t = _two_key_transport(monkeypatch)
    _drive(monkeypatch, [
        _http_error(429, DAILY_CAP_BODY),
        _http_error(429, DAILY_CAP_BODY),
    ])
    with pytest.raises(TransportError) as exc:
        t.complete("m", "p", 0.7, 1)
    msg = str(exc.value)
    assert "daily-capped" in msg and "reset in" in msg
    assert "sk-first" not in msg and "sk-second" not in msg   # never leak keys


def test_transient_429_backs_off_on_same_key(monkeypatch):
    t = _two_key_transport(monkeypatch)
    transient = json.dumps({"error": {"message": "overloaded", "code": 429}}).encode()
    seen, sleeps = _drive(monkeypatch, [
        _http_error(429, transient, retry_after="1"),
        OK_BODY,
    ])
    got = t.complete("m", "p", 0.7, 1)
    assert got.text == "READY"
    assert seen == ["Bearer sk-first", "Bearer sk-first"]      # no rotation
    assert sleeps and sleeps[0] == pytest.approx(2.0)          # Retry-After + 1


def test_in_body_daily_cap_also_rotates(monkeypatch):
    t = _two_key_transport(monkeypatch)
    in_body = json.loads(DAILY_CAP_BODY)                       # HTTP 200, error in body
    seen, sleeps = _drive(monkeypatch, [json.dumps(in_body).encode(), OK_BODY])
    got = t.complete("m", "p", 0.7, 1)
    assert got.text == "READY"
    assert seen == ["Bearer sk-first", "Bearer sk-second"]
    assert sleeps == []


def test_daily_cap_reset_parses_header_ms():
    reset = OpenRouterTransport._daily_cap_reset(DAILY_CAP_BODY.decode())
    header_ms = json.loads(DAILY_CAP_BODY)["error"]["metadata"]["headers"]["X-RateLimit-Reset"]
    assert reset == pytest.approx(float(header_ms) / 1000.0)  # exact, no clock
    assert OpenRouterTransport._daily_cap_reset('{"error":{"message":"nope"}}') is None
    fallback = OpenRouterTransport._daily_cap_reset("free-models-per-day (no json)")
    assert fallback == pytest.approx(time.time() + 6 * 3600, abs=30)


def test_env_file_fills_missing_numbered_keys(monkeypatch, tmp_path):
    from gauntlet import config as gconfig
    monkeypatch.setattr(gconfig, "ROOT", tmp_path)
    (tmp_path / ".env").write_text(
        "OPENROUTER_API_KEY=sk-filed\nOPENROUTER_API_KEY_2=sk-filed-2\n",
        encoding="utf-8")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    for i in range(2, 10):
        monkeypatch.delenv(f"OPENROUTER_API_KEY_{i}", raising=False)
    t = OpenRouterTransport()
    assert t.api_keys == ["sk-filed", "sk-filed-2"]
    # the environment still wins over the file for the same name
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-env")
    t2 = OpenRouterTransport()
    assert t2.api_keys == ["sk-env", "sk-filed-2"]
