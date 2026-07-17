"""Tests for security primitives and upstream fail-closed behaviour."""

from __future__ import annotations

import asyncio

import pytest
from cci.config import Settings
from cci.security import JwtVerifier, LickSigner, SecurityError
from cci.upstream import UpstreamClient, UpstreamError


def test_lick_signer_disabled_without_key():
    signer = LickSigner(Settings(lick_allow_dev_key=False))
    assert signer.enabled is False
    with pytest.raises(SecurityError) as exc:
        signer.sign({"a": 1})
    assert exc.value.code == "LICK_KEY_NOT_PROVISIONED"


def test_lick_sign_and_verify_roundtrip(signer):
    payload = {"topic": "t", "value": 42}
    sig = signer.sign(payload)
    assert signer.verify(payload, sig)


def test_lick_verify_rejects_tamper(signer):
    payload = {"topic": "t", "value": 42}
    sig = signer.sign(payload)
    assert signer.verify({"topic": "t", "value": 43}, sig) is False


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
    client = UpstreamClient(Settings(fleet_api_base_url=None))
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        asyncio.run(client.snapshot("cid"))
    assert exc.value.code == "UPSTREAM_NOT_CONFIGURED"


def test_upstream_parse_snapshot():
    body = {
        "agents": [{"agentId": "x", "capabilities": ["a"], "reputation": 0.7}],
        "insights": [
            {
                "id": "i",
                "agentId": "x",
                "topic": "t",
                "statement": "s",
                "stance": "SUPPORT",
                "confidence": 0.8,
            }
        ],
        "proposals": [{"id": "p", "topic": "t", "options": ["o1"]}],
        "votes": [{"proposalId": "p", "agentId": "x", "option": "o1"}],
    }
    snap = UpstreamClient.parse_snapshot(body)
    assert len(snap.agents) == 1
    assert snap.agents[0].agent_id == "x"
    assert len(snap.votes) == 1
