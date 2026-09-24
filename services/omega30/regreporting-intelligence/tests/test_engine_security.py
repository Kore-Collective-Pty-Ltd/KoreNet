"""Tests for the reg engine, reporting completeness/timeliness detection, alert
scoring, runbooks, LICK signing, JWT enforcement, and the upstream fail-closed
path. SHADOW-MODE: files nothing, submits nothing.
"""

from __future__ import annotations

import pytest
from reg.completeness import assess_obligations
from reg.config import Settings
from reg.engine import RegEngine
from reg.models import ObligationStatus, ReportingSnapshot
from reg.runbooks import (
    RB_COMPLETENESS_REVIEW,
    RB_COVERAGE_GAP,
    RB_LATE_SUBMISSION,
    RB_PROPOSE_FILING,
)
from reg.security import JwtVerifier, LickSigner, SecurityError
from reg.submissions import SubmissionsClient, SubmissionsError


def test_obligation_statuses(settings, obligations):
    by = {o.obligation: o for o in assess_obligations(obligations, settings)}
    assert by["obl-clear"].status == ObligationStatus.CLEAR
    assert by["obl-alert"].status == ObligationStatus.ALERT
    assert by["obl-monitor"].status == ObligationStatus.MONITOR


def test_finding_detection(settings, obligations):
    by = {o.obligation: o for o in assess_obligations(obligations, settings)}
    alert_finds = {f.finding for f in by["obl-alert"].findings}
    assert "completeness-shortfall" in alert_finds
    assert "late-submission" in alert_finds
    assert "submission-gap" in alert_finds
    assert by["obl-alert"].score == 90
    monitor_finds = {f.finding for f in by["obl-monitor"].findings}
    assert monitor_finds == {"coverage-gap"}
    assert by["obl-monitor"].score == 30
    assert by["obl-clear"].findings == []


def test_engine_signed_report_and_proposals(signer, settings, obligations):
    engine = RegEngine(settings, signer)
    report = engine.analyze(ReportingSnapshot(obligations=obligations), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.obligation_count == 3
    assert report.clear is False
    assert report.alert_count == 1
    assert report.monitor_count == 1
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_PROPOSE_FILING in ids
    assert RB_COMPLETENESS_REVIEW in ids
    assert RB_LATE_SUBMISSION in ids
    assert RB_COVERAGE_GAP in ids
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
    client = SubmissionsClient(Settings())
    assert client.configured is False
    with pytest.raises(SubmissionsError) as exc:
        import asyncio

        asyncio.run(client.snapshot("cid-2"))
    assert exc.value.http_status == 503
