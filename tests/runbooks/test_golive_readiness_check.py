"""Regression tests for golive_readiness_check plane classification (G-P1-007).

The probe must distinguish "reachable and correct" from "reachable via
wildcard/wrong backend" and from "unverifiable from here" (mTLS / auth). An
unverifiable plane stays non-green — fail-closed — but is labelled so the
readiness verdict is not a false RED.
"""

from __future__ import annotations
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "docs" / "runbooks" / "tools"))

from golive_readiness_check import _classify_plane  # noqa: E402


def _result(ok=True, status=200, body='{"status":"ok"}'):
    return {"ok": ok, "status": status, "body": body, "error": None}


class TestExpectBody:
    def test_matching_marker_stays_ok(self):
        r = _result(body='{"service":"mcp-korenet-server"}')
        _classify_plane({"expectBody": "mcp-korenet-server"}, r)
        assert r["ok"] is True
        assert r["classification"] == "OK"

    def test_missing_marker_is_wrong_backend_not_ok(self):
        # Wildcard korenet-api health document answering for an undefined host.
        r = _result(body='{"status":"Healthy","entries":{"korenet":{}}}')
        _classify_plane({"expectBody": "mcp-korenet-server"}, r)
        assert r["ok"] is False
        assert r["classification"] == "WRONG_BACKEND"

    def test_marker_not_enforced_without_expect_body(self):
        r = _result(body="Healthy")
        _classify_plane({}, r)
        assert r["ok"] is True
        assert r["classification"] == "OK"


class TestCredentialBarriers:
    def test_mtls_400_is_unverified_not_red(self):
        body = ("<html><title>400 No required SSL certificate was sent</title></html>")
        r = _result(ok=False, status=400, body=body)
        _classify_plane({"clientCertRequired": True}, r)
        assert r["ok"] is False
        assert r["classification"] == "UNVERIFIED_MTLS"

    def test_401_on_auth_required_is_unverified(self):
        r = _result(ok=False, status=401, body=None)
        _classify_plane({"authRequired": True}, r)
        assert r["classification"] == "UNVERIFIED_AUTH"

    def test_401_without_auth_required_stays_down(self):
        r = _result(ok=False, status=401, body=None)
        _classify_plane({}, r)
        assert r["classification"] == "DOWN"

    def test_500_is_down(self):
        r = _result(ok=False, status=500, body=None)
        _classify_plane({"clientCertRequired": True}, r)
        assert r["classification"] == "DOWN"


class TestRealRegistry:
    def test_shipped_registry_entries_classify_safely(self):
        import json

        reg = json.loads(
            (REPO_ROOT / "KoreNet.API" / "Fleet" / "fleet-sovereign-control-planes.json")
            .read_text(encoding="utf-8")
        )
        planes = reg["controlPlanes"]
        ids = [p["id"] for p in planes]
        assert len(ids) == len(set(ids)), "duplicate control-plane ids"
        urls = [p["url"] for p in planes]
        assert len(urls) == len(set(urls)), "duplicate probe urls (false coverage)"
        for p in planes:
            assert p["url"].startswith("https://"), p["id"]
            assert any(
                k in p for k in ("expectBody", "clientCertRequired", "authRequired")
            ) or p["id"] in {"sentinel-core", "sentinel-enforce",
                             "sentinel-omniview", "sentinel-live-monitor",
                             "governance-engine"}, (
                f"{p['id']} has no probe contract and no documented exemption"
            )
