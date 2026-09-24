"""Tests for the settlement-risk engine, Herstatt/CLS/fail classification,
runbooks, LICK signing, JWT enforcement, and the upstream fail-closed path.
SHADOW-MODE: settles nothing, moves no money.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from setrisk.config import Settings
from setrisk.engine import RiskEngine
from setrisk.models import FailBucket, ObligationStatus, RiskSnapshot
from setrisk.risk import score_obligations
from setrisk.runbooks import (
    RB_CHASE_CONFIRMATION,
    RB_ESCALATE_FAILRISK,
    RB_MITIGATE_HERSTATT,
    RB_ROUTE_CLS,
)
from setrisk.security import JwtVerifier, LickSigner, SecurityError
from setrisk.upstream import UpstreamClient, UpstreamError


def test_obligation_statuses(settings, obligations):
    by = {o.reference: o for o in score_obligations(obligations, settings)}
    assert by["OK-1"].status == ObligationStatus.OK
    assert by["HERSTATT-1"].status == ObligationStatus.CRITICAL
    assert by["FAILWARN-1"].status == ObligationStatus.AT_RISK
    assert by["FAILHIGH-1"].status == ObligationStatus.CRITICAL


def test_herstatt_exposure_and_cls_gap(settings, obligations):
    by = {o.reference: o for o in score_obligations(obligations, settings)}

    ok = by["OK-1"]
    assert ok.herstatt_risk is False and ok.herstatt_exposure == "0"
    assert ok.cls_gap is False and ok.fail_bucket == FailBucket.LOW

    h = by["HERSTATT-1"]
    assert h.herstatt_risk is True
    assert Decimal(h.herstatt_exposure) == Decimal("2000000")
    assert h.cls_gap is True  # CLS-eligible + member but settling correspondent

    # on-us leg carries no principal risk even though fail-risk is HIGH
    fh = by["FAILHIGH-1"]
    assert fh.herstatt_risk is False and fh.herstatt_exposure == "0"
    assert fh.fail_bucket == FailBucket.HIGH


def test_fail_buckets(settings, obligations):
    by = {o.reference: o for o in score_obligations(obligations, settings)}
    assert by["FAILWARN-1"].fail_bucket == FailBucket.MEDIUM
    assert by["FAILHIGH-1"].fail_bucket == FailBucket.HIGH


def test_engine_signed_report_and_proposals(signer, settings, obligations):
    engine = RiskEngine(settings, signer)
    report = engine.analyze(RiskSnapshot(obligations=obligations), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.obligation_count == 4
    assert report.all_clear is False
    assert report.herstatt_count == 1
    assert report.cls_gap_count == 1
    assert report.critical_count == 2
    assert Decimal(report.total_herstatt_exposure) == Decimal("2000000")
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_ROUTE_CLS in ids
    assert RB_MITIGATE_HERSTATT in ids
    assert RB_ESCALATE_FAILRISK in ids
    assert RB_CHASE_CONFIRMATION in ids
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"


def test_material_threshold_downgrades_small_herstatt():
    # A non-PvP leg with a timing gap but sub-material principal is AT_RISK,
    # not CRITICAL.
    s = Settings(lick_allow_dev_key=True, material_exposure=Decimal("1000000"))
    from setrisk.models import Obligation, SettlementMethod

    small = Obligation(
        reference="SMALL-1",
        payAmount=Decimal("10000"),
        method=SettlementMethod.CORRESPONDENT,
        confirmed=True,
        affirmed=True,
        hoursToPayCutoff=20,
        timingGapHours=6,
    )
    r = score_obligations([small], s)[0]
    assert r.herstatt_risk is True
    assert r.status == ObligationStatus.AT_RISK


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
