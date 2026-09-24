"""Tests for the AML engine, laundering-typology detection, alert scoring,
runbooks, LICK signing, JWT enforcement, and the upstream fail-closed path.
SHADOW-MODE: files nothing, freezes nothing.
"""

from __future__ import annotations

import pytest
from aml.config import Settings
from aml.engine import AmlEngine
from aml.models import MonitoringSnapshot, SubjectStatus
from aml.runbooks import (
    RB_ENHANCED_MONITORING,
    RB_FREEZE_REVIEW,
    RB_INVESTIGATE_NETWORK,
    RB_PROPOSE_SAR,
)
from aml.security import JwtVerifier, LickSigner, SecurityError
from aml.typologies import assess_subjects
from aml.upstream import UpstreamClient, UpstreamError


def test_subject_statuses(settings, subjects):
    by = {s.account: s for s in assess_subjects(subjects, settings)}
    assert by["acc-clear"].status == SubjectStatus.CLEAR
    assert by["acc-alert"].status == SubjectStatus.ALERT
    assert by["acc-monitor"].status == SubjectStatus.MONITOR


def test_typology_detection(settings, subjects):
    by = {s.account: s for s in assess_subjects(subjects, settings)}
    alert_types = {t.typology for t in by["acc-alert"].typologies}
    assert "structuring" in alert_types
    assert "layering" in alert_types
    assert "mule-network" in alert_types
    assert by["acc-alert"].score == 90
    monitor_types = {t.typology for t in by["acc-monitor"].typologies}
    assert monitor_types == {"smurfing"}
    assert by["acc-clear"].typologies == []


def test_engine_signed_report_and_proposals(signer, settings, subjects):
    engine = AmlEngine(settings, signer)
    report = engine.analyze(MonitoringSnapshot(subjects=subjects), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.subject_count == 3
    assert report.clear is False
    assert report.alert_count == 1
    assert report.monitor_count == 1
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_PROPOSE_SAR in ids
    assert RB_ENHANCED_MONITORING in ids
    assert RB_FREEZE_REVIEW in ids
    assert RB_INVESTIGATE_NETWORK in ids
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
