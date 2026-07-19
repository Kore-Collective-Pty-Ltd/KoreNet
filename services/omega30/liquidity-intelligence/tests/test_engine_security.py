"""Tests for the liquidity engine, LCR/NSFR/intraday classification, funding-gap
detection, runbooks, LICK signing, JWT enforcement, and the upstream fail-closed
path. SHADOW-MODE: raises no funding, moves no money.
"""

from __future__ import annotations

import pytest
from liq.config import Settings
from liq.engine import LiquidityEngine
from liq.liquidity import analyze_positions
from liq.models import LiquidityPosition, LiquiditySnapshot, PositionStatus
from liq.runbooks import (
    RB_FUNDING_GAP,
    RB_INTRADAY_BUFFER,
    RB_RAISE_HQLA,
    RB_RESTRUCTURE_FUNDING,
)
from liq.security import JwtVerifier, LickSigner, SecurityError
from liq.upstream import UpstreamClient, UpstreamError


def test_position_statuses(settings, positions):
    by = {f.entity: f for f in analyze_positions(positions, settings)}
    assert by["treasury"].status == PositionStatus.HEALTHY
    assert by["markets"].status == PositionStatus.WATCH
    assert by["em-desk"].status == PositionStatus.BREACH


def test_ratio_and_gap_detail(settings, positions):
    by = {f.entity: f for f in analyze_positions(positions, settings)}

    markets = by["markets"]
    assert markets.lcr == "1.0500"
    assert markets.watches == ["LCR"]
    assert markets.breaches == []

    em = by["em-desk"]
    assert em.lcr == "0.8000"
    assert em.nsfr == "0.8000"
    assert set(em.breaches) == {"LCR", "NSFR", "INTRADAY"}
    assert em.hqla_shortfall == "20"
    assert em.funding_gap == "20"
    assert em.intraday_headroom == "-20"


def test_no_outflows_is_healthy(settings):
    # Zero denominators -> ratios 'n/a', not a breach.
    pos = analyze_positions(
        [LiquidityPosition(entity="idle", currency="USD")], settings
    )[0]
    assert pos.lcr == "n/a"
    assert pos.nsfr == "n/a"
    assert pos.status == PositionStatus.HEALTHY


def test_engine_signed_report_and_proposals(signer, settings, positions):
    engine = LiquidityEngine(settings, signer)
    report = engine.analyze(LiquiditySnapshot(positions=positions), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.position_count == 3
    assert report.all_healthy is False
    assert report.breach_count == 1
    assert report.watch_count == 1
    assert report.worst_lcr == "0.8000"
    assert report.worst_nsfr == "0.8000"
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_RAISE_HQLA in ids
    assert RB_RESTRUCTURE_FUNDING in ids
    assert RB_INTRADAY_BUFFER in ids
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
    client = UpstreamClient(Settings())
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        import asyncio

        asyncio.run(client.snapshot("cid-2"))
    assert exc.value.http_status == 503
