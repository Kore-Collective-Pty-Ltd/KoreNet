"""Tests for the treasury-efficiency engine, idle-liquidity detection, corridor
cost efficiency, runbooks, LICK signing, JWT enforcement, and the upstream
fail-closed path. Exact Decimal arithmetic; SHADOW-MODE (no money moves).
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from tei.config import Settings
from tei.efficiency import assess_accounts, assess_corridors
from tei.engine import EfficiencyEngine
from tei.models import (
    AccountStatus,
    CorridorStatus,
    TreasurySnapshot,
)
from tei.runbooks import (
    RB_DEPLOY_UNDERYIELDING,
    RB_REBALANCE_IDLE,
    RB_RENEGOTIATE_CORRIDOR,
    RB_REROUTE_CORRIDOR,
)
from tei.security import JwtVerifier, LickSigner, SecurityError
from tei.upstream import UpstreamClient, UpstreamError


def test_account_statuses(settings, accounts):
    by = {a.name: a for a in assess_accounts(accounts, settings)}
    assert by["ops-usd"].status == AccountStatus.OPTIMAL
    assert by["reserve-zar"].status == AccountStatus.IDLE
    assert by["savings-eur"].status == AccountStatus.UNDERYIELDING
    assert by["petty-gbp"].status == AccountStatus.OPTIMAL


def test_account_detail(settings, accounts):
    by = {a.name: a for a in assess_accounts(accounts, settings)}
    assert by["reserve-zar"].idle_amount == Decimal("4000000.00")
    assert by["savings-eur"].opportunity_bps == 250
    assert by["ops-usd"].idle_amount == Decimal("100000.00")


def test_corridor_efficiency(settings, corridors):
    by = {c.name: c for c in assess_corridors(corridors, settings)}
    assert by["za-us"].status == CorridorStatus.INEFFICIENT
    assert by["za-us"].excess_bps == 40
    assert by["za-us"].monthly_overspend == Decimal("40000.00")
    assert by["us-eu"].status == CorridorStatus.EFFICIENT
    # Above-benchmark cost is still reported even when within tolerance.
    assert by["us-eu"].monthly_overspend == Decimal("4000.00")


def test_engine_signed_report_and_proposals(signer, settings, accounts, corridors):
    engine = EfficiencyEngine(settings, signer)
    report = engine.analyze(
        TreasurySnapshot(accounts=accounts, corridors=corridors), "cid-1"
    )
    assert report.correlation_id == "cid-1"
    assert report.account_count == 4
    assert report.corridor_count == 2
    assert report.all_efficient is False
    assert report.idle_account_count == 1
    assert report.underyielding_count == 1
    assert report.inefficient_corridor_count == 1
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_REBALANCE_IDLE in ids
    assert RB_DEPLOY_UNDERYIELDING in ids
    assert RB_REROUTE_CORRIDOR in ids
    assert RB_RENEGOTIATE_CORRIDOR in ids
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
