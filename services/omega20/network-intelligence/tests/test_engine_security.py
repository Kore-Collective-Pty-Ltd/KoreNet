"""Tests for the network engine, reachability/egress/latency analysis, NSG/route
drift, runbooks, LICK signing, JWT enforcement, and upstream fail-closed.
"""

from __future__ import annotations

import pytest
from net.config import Settings
from net.engine import NetworkEngine
from net.models import NetworkSnapshot, PathStatusLevel
from net.paths import assess_paths, detect_nsg_drift, detect_route_drift
from net.runbooks import (
    RB_BLOCK_EGRESS,
    RB_FIX_ROUTE,
    RB_OPEN_REQUIRED,
    RB_TIGHTEN_NSG,
)
from net.security import JwtVerifier, LickSigner, SecurityError
from net.upstream import UpstreamClient, UpstreamError


def test_path_statuses(settings, paths):
    by = {(s.source, s.dest): s for s in assess_paths(paths, settings)}
    assert by[("app", "db")].status == PathStatusLevel.OK
    assert by[("app", "cache")].status == PathStatusLevel.FAIL
    assert by[("app", "cache")].blocked_required is True
    assert by[("app", "0.0.0.0/0")].status == PathStatusLevel.FAIL
    assert by[("app", "0.0.0.0/0")].egress_exposed is True
    assert by[("app", "admin")].status == PathStatusLevel.WARN
    assert by[("app", "admin")].unexpected_allow is True
    assert by[("app", "api")].status == PathStatusLevel.WARN
    assert by[("app", "api")].latency_breach is True


def test_drift_detection(nsg_rules, routes):
    assert "allow-ssh:Deny->Allow" in detect_nsg_drift(nsg_rules)
    assert "default:10.0.0.254->10.0.0.1" in detect_route_drift(routes)
    assert detect_nsg_drift([r for r in nsg_rules if r.name == "allow-https"]) == []


def test_engine_signed_report_and_proposals(signer, settings, paths, nsg_rules, routes):
    engine = NetworkEngine(settings, signer)
    report = engine.analyze(
        NetworkSnapshot(paths=paths, nsgRules=nsg_rules, routes=routes), "cid-1"
    )
    assert report.correlation_id == "cid-1"
    assert report.path_count == 5
    assert report.all_paths_healthy is False
    assert report.failing_count == 2
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_OPEN_REQUIRED in ids
    assert RB_BLOCK_EGRESS in ids
    assert RB_TIGHTEN_NSG in ids
    assert RB_FIX_ROUTE in ids
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"


def test_lick_sign_and_verify(signer):
    payload = {"a": 1, "b": "two"}
    sig = signer.sign(payload)
    assert signer.verify(payload, sig) is True
    assert signer.verify({"a": 2}, sig) is False


def test_lick_disabled_refuses():
    disabled = LickSigner(Settings(lick_allow_dev_key=False))
    assert disabled.enabled is False
    with pytest.raises(SecurityError):
        disabled.sign({"x": 1})


def test_jwt_enforced_missing_token():
    verifier = JwtVerifier(Settings(auth_enforce=True))
    with pytest.raises(SecurityError) as exc:
        verifier.verify(None)
    assert exc.value.http_status == 401


def test_jwt_not_enforced_anonymous():
    verifier = JwtVerifier(Settings(auth_enforce=False))
    claims = verifier.verify(None)
    assert claims["sub"] == "anonymous"
    assert claims["verified"] is False


def test_upstream_not_configured_fail_closed():
    client = UpstreamClient(Settings())
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        import asyncio

        asyncio.run(client.snapshot("cid-2"))
    assert exc.value.http_status == 503
