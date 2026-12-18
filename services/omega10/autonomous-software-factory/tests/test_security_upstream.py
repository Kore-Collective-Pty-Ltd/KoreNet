"""Tests for security primitives and upstream fail-closed behaviour."""

from __future__ import annotations

import asyncio

import pytest
from asf.config import Settings
from asf.security import JwtVerifier, LickSigner, SecurityError
from asf.upstream import UpstreamClient, UpstreamError


def test_lick_signer_disabled_without_key():
    signer = LickSigner(Settings(lick_allow_dev_key=False))
    assert signer.enabled is False
    with pytest.raises(SecurityError) as exc:
        signer.sign({"a": 1})
    assert exc.value.code == "LICK_KEY_NOT_PROVISIONED"


def test_lick_sign_and_verify_roundtrip(signer):
    payload = {"pipeline": "ci", "health": 0.9}
    sig = signer.sign(payload)
    assert signer.verify(payload, sig)


def test_lick_verify_rejects_tamper(signer):
    payload = {"pipeline": "ci", "health": 0.9}
    sig = signer.sign(payload)
    assert signer.verify({"pipeline": "ci", "health": 0.1}, sig) is False


def test_jwt_not_enforced_allows_anonymous():
    verifier = JwtVerifier(Settings(auth_enforce=False))
    claims = verifier.verify(None)
    assert claims["verified"] is False


def test_jwt_enforced_requires_token():
    verifier = JwtVerifier(Settings(auth_enforce=True))
    with pytest.raises(SecurityError) as exc:
        verifier.verify(None)
    assert exc.value.code == "JWT_MISSING"


def test_jwt_enforced_without_key_fails_closed():
    verifier = JwtVerifier(Settings(auth_enforce=True, jwt_public_key=None))
    with pytest.raises(SecurityError) as exc:
        verifier.verify("a.b.c")
    assert exc.value.code == "JWT_KEY_NOT_PROVISIONED"


def test_upstream_fail_closed_when_unconfigured():
    client = UpstreamClient(Settings(delivery_api_base_url=None))
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        asyncio.run(client.snapshot("cid"))
    assert exc.value.code == "UPSTREAM_NOT_CONFIGURED"


def test_upstream_parse_snapshot():
    body = {
        "workflowRuns": [
            {"id": "1", "name": "ci", "conclusion": "success", "durationSeconds": 100}
        ],
        "pullRequests": [{"number": 1, "additions": 5, "deletions": 1}],
        "testResults": [{"id": "t", "name": "x", "outcome": "pass"}],
        "deployments": [{"id": "d", "environment": "production", "status": "success"}],
        "windowDays": 14,
    }
    snap = UpstreamClient.parse_snapshot(body)
    assert len(snap.workflow_runs) == 1
    assert snap.workflow_runs[0].name == "ci"
    assert snap.window_days == 14
    assert len(snap.deployments) == 1
