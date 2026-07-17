"""Tests for the supply-chain engine, CVE/license/provenance risk, SBOM diff,
runbooks, LICK signing, JWT enforcement, and the upstream fail-closed path.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from sci.config import Settings
from sci.engine import SupplyChainEngine
from sci.models import (
    ComponentStatus,
    LicenseStatus,
    Severity,
    SupplyChainSnapshot,
)
from sci.risk import assess_components, diff_sbom
from sci.runbooks import (
    RB_BLOCK_UNATTESTED,
    RB_PATCH,
    RB_REPLACE_LICENSE,
    RB_UPGRADE,
)
from sci.security import JwtVerifier, LickSigner, SecurityError
from sci.upstream import UpstreamClient, UpstreamError


def test_component_statuses(settings, components):
    by = {c.name: c for c in assess_components(components, settings)}
    assert by["libsafe"].status == ComponentStatus.OK
    assert by["libcrit"].status == ComponentStatus.FAIL
    assert by["libgpl"].status == ComponentStatus.FAIL
    assert by["libunattested"].status == ComponentStatus.FAIL
    assert by["liboutdated"].status == ComponentStatus.FAIL


def test_risk_details(settings, components):
    by = {c.name: c for c in assess_components(components, settings)}
    assert by["libcrit"].critical_count == 1
    assert by["libcrit"].max_severity == Severity.CRITICAL
    assert by["libcrit"].risk_score == Decimal("40")
    assert by["libcrit"].fixable is True
    assert by["libgpl"].license_status == LicenseStatus.DENIED
    assert by["libgpl"].risk_score == Decimal("30")
    assert by["liboutdated"].fixable is False
    assert by["libsafe"].risk_score == Decimal("0")


def test_sbom_diff(components, baseline):
    diff = diff_sbom(components, baseline)
    assert "liboutdated:1.5.0->1.0.0" in diff.version_changed
    assert diff.added == []
    assert diff.removed == []
    assert diff.has_change is True


def test_engine_signed_report_and_proposals(signer, settings, components, baseline):
    engine = SupplyChainEngine(settings, signer)
    report = engine.analyze(
        SupplyChainSnapshot(components=components, baseline=baseline), "cid-1"
    )
    assert report.correlation_id == "cid-1"
    assert report.component_count == 5
    assert report.all_components_healthy is False
    assert report.failing_count == 4
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_PATCH in ids
    assert RB_UPGRADE in ids
    assert RB_REPLACE_LICENSE in ids
    assert RB_BLOCK_UNATTESTED in ids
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
