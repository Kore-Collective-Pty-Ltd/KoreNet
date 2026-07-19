"""Tests for the reconciliation engine, break/unmatched classification, aging,
runbooks, LICK signing, JWT enforcement, and the upstream fail-closed path.
SHADOW-MODE: posts nothing, moves no money.
"""

from __future__ import annotations

import pytest
from recon.config import Settings
from recon.engine import ReconEngine
from recon.models import AccountStatus, ReconSnapshot
from recon.recon import reconcile_accounts
from recon.runbooks import (
    RB_CHASE_UNMATCHED,
    RB_ESCALATE_STALE,
    RB_INVESTIGATE_BREAK,
    RB_WRITE_OFF_REVIEW,
)
from recon.security import JwtVerifier, LickSigner, SecurityError
from recon.upstream import UpstreamClient, UpstreamError


def test_account_statuses(settings, accounts):
    by = {a.account: a for a in reconcile_accounts(accounts, settings)}
    assert by["nostro-usd-citi"].status == AccountStatus.RECONCILED
    assert by["nostro-eur-db"].status == AccountStatus.BREAKS
    assert by["vostro-zar-sarb"].status == AccountStatus.CRITICAL


def test_break_and_unmatched_detail(settings, accounts):
    by = {a.account: a for a in reconcile_accounts(accounts, settings)}
    eur = by["nostro-eur-db"]
    c = next(b for b in eur.breaks if b.reference == "C")
    assert c.kind == "amount" and c.material is True and c.delta == "2000"
    d = next(u for u in eur.unmatched if u.reference == "D")
    assert d.side == "our" and d.stale is False and d.critical is False

    zar = by["vostro-zar-sarb"]
    e = next(b for b in zar.breaks if b.reference == "E")
    assert e.material is False and e.delta == "10"
    f = next(u for u in zar.unmatched if u.reference == "F")
    assert f.side == "their" and f.critical is True and f.age_days == 45


def test_engine_signed_report_and_proposals(signer, settings, accounts):
    engine = ReconEngine(settings, signer)
    report = engine.analyze(ReconSnapshot(accounts=accounts), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.account_count == 3
    assert report.all_reconciled is False
    assert report.break_count == 2
    assert report.unmatched_count == 2
    assert report.critical_count == 1
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_INVESTIGATE_BREAK in ids
    assert RB_CHASE_UNMATCHED in ids
    assert RB_ESCALATE_STALE in ids
    assert RB_WRITE_OFF_REVIEW in ids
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
