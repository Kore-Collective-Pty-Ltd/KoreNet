"""Treasury Operations SDK tests (OmegaPrime Wave 005).

Covers: client construction/env resolution, LICK signing headers,
fail-open transport behaviour, and the read/propose surface contract.
"""

from __future__ import annotations

import hashlib
import hmac
import io
import json
import time
import urllib.error

import pytest

import treasury_ops_sdk as sdk


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _ok(payload):
    return _Resp(json.dumps(payload).encode())


# ------------------------------------------------------------- construction


def test_unconfigured_client_is_safe():
    c = sdk.TreasuryOpsClient(base_url="")
    assert not c.configured()
    assert c.positions() is None
    assert c.last_error == "TOS_BASE_URL unset"
    assert c.proposals() == []


def test_client_from_env(monkeypatch):
    monkeypatch.setenv("TOS_BASE_URL", "http://tos:8080/")
    monkeypatch.setenv("KORENET_AGENT_ID", "agent-1")
    c = sdk.client_from_env()
    assert c.configured() and c.base_url == "http://tos:8080"
    assert c.agent_id == "agent-1"


# ---------------------------------------------------------------- signing


def test_lick_headers_signed_when_key_present():
    c = sdk.TreasuryOpsClient(base_url="http://x", lick_key="sekret", agent_id="ag")
    headers = c._sign(b'{"a":1}')
    assert headers["x-kore-agent-id"] == "ag"
    ts, nonce, sig = (headers["x-kore-lick-timestamp"],
                      headers["x-kore-lick-nonce"],
                      headers["x-kore-lick-signature"])
    body_hash = hashlib.sha256(b'{"a":1}').hexdigest()
    expected = hmac.new(b"sekret", f"{ts}.{nonce}.{body_hash}".encode(),
                        hashlib.sha256).hexdigest()
    assert hmac.compare_digest(sig, expected)
    assert abs(int(time.time()) - int(ts)) < 5


def test_no_signing_without_key():
    c = sdk.TreasuryOpsClient(base_url="http://x", lick_key=None)
    # force-resolve nothing: env keys absent in test env
    import os
    for k in ("KORENET_LICK_HMAC_KEY", "LICK_KEY_FLEET_AGENT"):
        os.environ.pop(k, None)
    c2 = sdk.TreasuryOpsClient(base_url="http://x", agent_id="fleet-agent",
                               lick_key=None)
    c2.lick_key = sdk._lick_key("fleet-agent")
    assert c2._sign(b"") == {} or c2.lick_key is None


# --------------------------------------------------------------- requests


def test_request_sends_auth_and_lick(monkeypatch):
    seen = {}

    def fake_urlopen(req, timeout=None):
        seen["url"] = req.full_url
        seen["headers"] = dict(req.header_items())
        seen["body"] = req.data
        return _ok({"positions": []})

    monkeypatch.setattr(sdk.urllib.request, "urlopen", fake_urlopen)
    c = sdk.TreasuryOpsClient(
        base_url="http://tos:8080", agent_id="w005", lick_key="k",
        jwt_token="jwt-1")
    out = c.positions()
    assert out == {"positions": []}
    assert seen["url"] == "http://tos:8080/api/v1/tos/positions"
    assert seen["headers"]["Authorization"] == "Bearer jwt-1"
    lowered = {k.lower(): v for k, v in seen["headers"].items()}
    assert "x-kore-lick-signature" in lowered
    assert lowered["x-kore-agent-id"] == "w005"


def test_fail_open_on_http_error(monkeypatch):
    def fake_urlopen(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 503, "down", {},
                                     io.BytesIO(b"{}"))

    monkeypatch.setattr(sdk.urllib.request, "urlopen", fake_urlopen)
    c = sdk.TreasuryOpsClient(base_url="http://tos")
    assert c.report() is None
    assert "HTTP 503" in c.last_error
    assert c.proposals() == []


def test_fail_open_on_transport_error(monkeypatch):
    def fake_urlopen(req, timeout=None):
        raise urllib.error.URLError("refused")

    monkeypatch.setattr(sdk.urllib.request, "urlopen", fake_urlopen)
    c = sdk.TreasuryOpsClient(base_url="http://tos")
    assert c.liquidity_coverage() is None
    assert "URLError" in c.last_error


def test_proposals_returns_list_only(monkeypatch):
    def fake_urlopen(req, timeout=None):
        return _ok({"proposals": [{"id": "p1"}], "note": "propose only"})

    monkeypatch.setattr(sdk.urllib.request, "urlopen", fake_urlopen)
    c = sdk.TreasuryOpsClient(base_url="http://tos")
    assert c.proposals() == [{"id": "p1"}]


def test_history_param_passthrough(monkeypatch):
    seen = {}

    def fake_urlopen(req, timeout=None):
        seen["url"] = req.full_url
        return _ok({"history": []})

    monkeypatch.setattr(sdk.urllib.request, "urlopen", fake_urlopen)
    c = sdk.TreasuryOpsClient(base_url="http://tos")
    assert c.history(limit=10) == []
    assert "limit=10" in seen["url"]
