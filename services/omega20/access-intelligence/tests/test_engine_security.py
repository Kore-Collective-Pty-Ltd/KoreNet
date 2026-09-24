"""Tests for the access engine, over-privilege / dormancy / RBAC-drift / MFA
analysis, runbooks, LICK signing, JWT enforcement, and upstream fail-closed.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from aei.access import assess_identities
from aei.config import Settings
from aei.engine import AccessEngine
from aei.models import AccessSnapshot, IdentityStatus
from aei.runbooks import (
    RB_DISABLE_DORMANT,
    RB_ENFORCE_MFA,
    RB_REVOKE_UNUSED,
    RB_RIGHTSIZE_ROLE,
)
from aei.security import JwtVerifier, LickSigner, SecurityError
from aei.upstream import UpstreamClient, UpstreamError


def test_identity_statuses(settings, identities):
    by = {i.name: i for i in assess_identities(identities, settings)}
    assert by["svc-clean"].status == IdentityStatus.OK
    assert by["user-dormant"].status == IdentityStatus.FAIL
    assert by["user-overpriv"].status == IdentityStatus.FAIL
    assert by["svc-nomfa"].status == IdentityStatus.FAIL
    assert by["user-drift"].status == IdentityStatus.WARN


def test_analysis_details(settings, identities):
    by = {i.name: i for i in assess_identities(identities, settings)}
    assert by["user-overpriv"].over_privileged is True
    assert by["user-overpriv"].unused_ratio == Decimal("0.8")
    assert by["user-dormant"].dormant is True
    assert by["svc-nomfa"].mfa_gap is True
    assert by["user-drift"].extra_roles == ["admin"]
    assert by["svc-clean"].risk_score == Decimal("0")


def test_engine_signed_report_and_proposals(signer, settings, identities):
    engine = AccessEngine(settings, signer)
    report = engine.analyze(AccessSnapshot(identities=identities), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.identity_count == 5
    assert report.all_identities_healthy is False
    assert report.failing_count == 3
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_REVOKE_UNUSED in ids
    assert RB_DISABLE_DORMANT in ids
    assert RB_ENFORCE_MFA in ids
    assert RB_RIGHTSIZE_ROLE in ids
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
