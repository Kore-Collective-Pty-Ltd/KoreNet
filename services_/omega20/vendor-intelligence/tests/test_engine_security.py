"""Tests for the Vendor Spend Intelligence scoring engine and security layer.

These assert EXACT Decimal scores; the domain is deterministic by design.
"""

from decimal import Decimal

import pytest
from ven.checks import detect_contract_risk, score_license, score_licenses
from ven.config import Settings
from ven.engine import SpendEngine
from ven.models import DimensionStatus, License, LicenseStatus, SpendSnapshot
from ven.runbooks import (
    RB_CONSOLIDATE,
    RB_CONTRACT_RECONCILE,
    RB_RENEWAL_REVIEW,
    RB_RIGHTSIZE,
)
from ven.security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from ven.upstream import UpstreamClient, UpstreamError


def _by_name(licenses, name):
    return next(a for a in licenses if a.name == name)


def test_license_statuses(settings: Settings, licenses):
    scored = score_licenses(licenses, settings)
    assert _by_name(scored, "seat-collab").status == LicenseStatus.HEALTHY
    assert _by_name(scored, "erp-suite").status == LicenseStatus.FAILING
    assert _by_name(scored, "analytics").status == LicenseStatus.DEGRADED


def test_scored_licenses_sorted_ascending(settings: Settings, licenses):
    scored = score_licenses(licenses, settings)
    scores = [a.license_score for a in scored]
    assert scores == sorted(scores)
    assert scored[0].name == "erp-suite"


def test_healthy_license_exact_scores(settings: Settings, licenses):
    a = score_license(licenses[0], settings)
    assert a.renewal.score == Decimal("1")
    assert a.utilisation.score == Decimal("0.9600")
    assert a.rightsizing.score == Decimal("1")
    assert a.spend.score == Decimal("1")
    assert a.contract.score == Decimal("1")
    assert a.license_score == Decimal("0.9920")
    assert a.status == LicenseStatus.HEALTHY


def test_failing_license_all_dimensions_fail(settings: Settings, licenses):
    a = score_license(licenses[1], settings)
    assert a.renewal.status == DimensionStatus.FAIL
    assert a.utilisation.status == DimensionStatus.FAIL
    assert a.rightsizing.status == DimensionStatus.FAIL
    assert a.spend.status == DimensionStatus.FAIL
    assert a.contract.status == DimensionStatus.FAIL
    assert a.renewal.score == Decimal("0.2222")
    assert a.utilisation.score == Decimal("0.2400")
    assert a.rightsizing.score == Decimal("0")
    assert a.spend.score == Decimal("0.4000")
    assert a.contract.score == Decimal("0")
    assert a.license_score == Decimal("0.1724")
    assert a.status == LicenseStatus.FAILING


def test_degraded_license_exact_scores(settings: Settings, licenses):
    a = score_license(licenses[2], settings)
    assert a.renewal.score == Decimal("1")
    assert a.utilisation.score == Decimal("0.9200")
    assert a.rightsizing.score == Decimal("1")
    assert a.spend.score == Decimal("1")
    assert a.contract.score == Decimal("0.5")
    assert a.contract.status == DimensionStatus.FAIL
    assert a.license_score == Decimal("0.8840")
    assert a.status == LicenseStatus.DEGRADED


def test_contract_risk_detection(licenses):
    erp = licenses[1]
    risk = detect_contract_risk(erp.entitlements, erp.expected_entitlements)
    assert "advanced-reporting" in risk.missing_required
    assert "legacy-module" in risk.added
    assert "legacy-module" in risk.locked_waste
    assert risk.has_risk

    analytics = licenses[2]
    risk2 = detect_contract_risk(
        analytics.entitlements, analytics.expected_entitlements
    )
    assert "core:enterprise->standard" in risk2.tier_changed
    assert risk2.has_risk


def test_contract_no_expected_passes(settings: Settings):
    lic = License(
        vendor="V", name="n", seatsPurchased=10, seatsActive=10, seatsNeeded=10
    )
    a = score_license(lic, settings)
    assert a.contract.status == DimensionStatus.PASS
    assert a.contract.score == Decimal("1")
    assert not a.contract_risk.has_risk


def test_annual_billing_spend_prorated(settings: Settings):
    lic = License(
        vendor="AnnualCo",
        name="yearly",
        currency="USD",
        seatsPurchased=100,
        seatsActive=10,
        seatsNeeded=10,
        unitCost=Decimal("1200.00"),
        billingPeriod="annual",
        renewalInDays=365,
        renewalReviewWindowDays=60,
    )
    a = score_license(lic, settings)
    # monthly unit = 1200/12 = 100.00; unused = 90; wasted = 9000/mo => FAIL.
    assert a.spend.status == DimensionStatus.FAIL


def test_engine_signs_report(settings: Settings, signer: LickSigner, licenses):
    engine = SpendEngine(settings, signer)
    cid = new_correlation_id()
    report = engine.analyze(SpendSnapshot(licenses=licenses), cid)

    assert report.license_count == 3
    assert report.all_licenses_healthy is False
    assert report.failing_count == 1
    assert report.lick_signature is not None
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"
    assert report.correlation_id == cid


def test_engine_proposes_all_runbooks(settings: Settings, signer: LickSigner, licenses):
    engine = SpendEngine(settings, signer)
    report = engine.analyze(SpendSnapshot(licenses=licenses), new_correlation_id())
    ids = {p.runbook_id for p in report.proposals}
    assert RB_RIGHTSIZE in ids
    assert RB_CONTRACT_RECONCILE in ids
    assert RB_CONSOLIDATE in ids
    assert RB_RENEWAL_REVIEW in ids
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"
        assert p.execution_tool == "runbooks_execute"


def test_lick_sign_and_verify_roundtrip(signer: LickSigner):
    assert signer.enabled
    payload = {"a": 1, "b": "two"}
    sig = signer.sign(payload)
    assert sig.to_dict()["algorithm"] == "HMAC-SHA256"
    from ven.security import LickSignature

    parsed = LickSignature(
        signature=sig.signature,
        timestamp=sig.timestamp,
        nonce=sig.nonce,
        key_id=sig.key_id,
    )
    assert signer.verify(payload, parsed) is True
    assert signer.verify({"a": 2}, parsed) is False


def test_lick_disabled_refuses_to_sign():
    disabled = LickSigner(Settings(lick_key=None, lick_allow_dev_key=False))
    assert disabled.enabled is False
    with pytest.raises(SecurityError) as exc:
        disabled.sign({"x": 1})
    assert exc.value.code == "LICK_KEY_NOT_PROVISIONED"
    assert exc.value.http_status == 503


def test_jwt_enforced_missing_token_rejected():
    verifier = JwtVerifier(Settings(auth_enforce=True))
    with pytest.raises(SecurityError) as exc:
        verifier.verify(None)
    assert exc.value.code == "JWT_MISSING"
    assert exc.value.http_status == 401


def test_jwt_not_enforced_allows_anonymous():
    verifier = JwtVerifier(Settings(auth_enforce=False))
    claims = verifier.verify(None)
    assert claims["sub"] == "anonymous"
    assert claims["verified"] is False


def test_upstream_not_configured_fails_closed():
    client = UpstreamClient(Settings(spend_api_base_url=None))
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        import asyncio

        asyncio.run(client.snapshot(new_correlation_id()))
    assert exc.value.code == "UPSTREAM_NOT_CONFIGURED"
    assert exc.value.http_status == 503
