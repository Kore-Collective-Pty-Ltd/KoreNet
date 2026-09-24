"""Tests for the fraud engine, signal detection (velocity/amount/geo/ATO),
scoring, runbooks, LICK signing, JWT enforcement, and the upstream fail-closed
path. SHADOW-MODE: blocks nothing, holds nothing.
"""

from __future__ import annotations

import pytest
from fraud.config import Settings
from fraud.engine import FraudEngine
from fraud.models import FraudSnapshot, SubjectStatus
from fraud.runbooks import (
    RB_BLOCK_DEVICE_REVIEW,
    RB_HOLD_REVIEW,
    RB_INVESTIGATE_VELOCITY,
    RB_STEP_UP_AUTH,
)
from fraud.security import JwtVerifier, LickSigner, SecurityError
from fraud.signals import assess_subjects
from fraud.upstream import UpstreamClient, UpstreamError


def test_subject_statuses(settings, subjects):
    by = {s.account: s for s in assess_subjects(subjects, settings)}
    assert by["acc-clear"].status == SubjectStatus.CLEAR
    assert by["acc-ato"].status == SubjectStatus.BLOCK_REVIEW
    assert by["acc-velgeo"].status == SubjectStatus.REVIEW


def test_signal_detection(settings, subjects):
    by = {s.account: s for s in assess_subjects(subjects, settings)}
    ato_sigs = {h.signal for h in by["acc-ato"].signals}
    assert "amount" in ato_sigs
    assert "ato" in ato_sigs
    assert by["acc-ato"].score == 65
    velgeo_sigs = {h.signal for h in by["acc-velgeo"].signals}
    assert "velocity" in velgeo_sigs
    assert "geo" in velgeo_sigs
    assert by["acc-clear"].signals == []


def test_engine_signed_report_and_proposals(signer, settings, subjects):
    engine = FraudEngine(settings, signer)
    report = engine.analyze(FraudSnapshot(subjects=subjects), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.subject_count == 3
    assert report.clear is False
    assert report.block_review_count == 1
    assert report.review_count == 1
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_STEP_UP_AUTH in ids
    assert RB_HOLD_REVIEW in ids
    assert RB_BLOCK_DEVICE_REVIEW in ids
    assert RB_INVESTIGATE_VELOCITY in ids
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
