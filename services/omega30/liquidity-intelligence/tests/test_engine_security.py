"""Tests for the liq engine, LCR/NSFR proxy + buffer-breach detection, bucket
scoring, runbooks, LICK signing, JWT enforcement, and the upstream fail-closed
path. SHADOW-MODE: moves no funds, reserves no liquidity, executes no transfer.
"""

from __future__ import annotations

import pytest
from liq.buffer import assess_buckets
from liq.config import Settings
from liq.engine import LiqEngine
from liq.models import BucketStatus, LiquiditySnapshot
from liq.positions import PositionsClient, PositionsError
from liq.runbooks import (
    RB_BUFFER_REVIEW,
    RB_FUNDING_GAP,
    RB_INTRADAY_SMOOTHING,
    RB_PREFUND,
)
from liq.security import JwtVerifier, LickSigner, SecurityError


def test_bucket_statuses(settings, buckets):
    by = {b.currency: b for b in assess_buckets(buckets, settings)}
    assert by["EUR"].status == BucketStatus.CLEAR
    assert by["USD"].status == BucketStatus.ALERT
    assert by["GBP"].status == BucketStatus.MONITOR


def test_finding_detection(settings, buckets):
    by = {b.currency: b for b in assess_buckets(buckets, settings)}
    alert_finds = {f.finding for f in by["USD"].findings}
    assert "lcr-breach" in alert_finds
    assert "buffer-breach" in alert_finds
    assert "funding-gap" in alert_finds
    assert "nsfr-breach" not in alert_finds
    assert by["USD"].score == 90
    monitor_finds = {f.finding for f in by["GBP"].findings}
    assert monitor_finds == {"nsfr-breach"}
    assert by["GBP"].score == 30
    assert by["EUR"].findings == []


def test_engine_signed_report_and_proposals(signer, settings, buckets):
    engine = LiqEngine(settings, signer)
    report = engine.analyze(LiquiditySnapshot(buckets=buckets), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.bucket_count == 3
    assert report.clear is False
    assert report.alert_count == 1
    assert report.monitor_count == 1
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_PREFUND in ids
    assert RB_BUFFER_REVIEW in ids
    assert RB_INTRADAY_SMOOTHING in ids
    assert RB_FUNDING_GAP in ids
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
    client = PositionsClient(Settings())
    assert client.configured is False
    with pytest.raises(PositionsError) as exc:
        import asyncio

        asyncio.run(client.snapshot("cid-2"))
    assert exc.value.http_status == 503
