"""Tests for the sanctions engine, deterministic watchlist match scoring, match
classification, runbooks, LICK signing, JWT enforcement, and the upstream
fail-closed path. SHADOW-MODE: blocks nothing, freezes nothing, files nothing.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from sanc.config import Settings
from sanc.engine import SancEngine
from sanc.models import MatchClass, PartyStatus, ScreeningSnapshot, WatchlistSource
from sanc.runbooks import (
    RB_CLEAR_FALSE_POSITIVE,
    RB_FILE_SAR_REVIEW,
    RB_PROPOSE_ESCALATE_HIT,
    RB_REVIEW_POTENTIAL,
)
from sanc.screening import screen_parties
from sanc.security import JwtVerifier, LickSigner, SecurityError
from sanc.upstream import UpstreamClient, UpstreamError


def test_party_statuses(settings, parties, watchlist):
    by = {a.party: a for a in screen_parties(parties, watchlist, settings)}
    assert by["party-hit"].status == PartyStatus.HIT
    assert by["party-review"].status == PartyStatus.REVIEW
    assert by["party-clear"].status == PartyStatus.CLEAR


def test_match_detection(settings, parties, watchlist):
    by = {a.party: a for a in screen_parties(parties, watchlist, settings)}

    hit = by["party-hit"]
    assert hit.matches[0].match_class == MatchClass.TRUE
    assert hit.matches[0].source == WatchlistSource.OFAC
    assert hit.matches[0].match_score == Decimal("100.00")

    review = by["party-review"]
    assert review.match_count == 1
    assert review.matches[0].match_class == MatchClass.POTENTIAL
    assert review.matches[0].source == WatchlistSource.UN
    assert review.matches[0].match_score == Decimal("80.00")

    assert by["party-clear"].matches == []
    assert by["party-clear"].score == Decimal("0")


def test_engine_signed_report_and_proposals(signer, settings, parties, watchlist):
    engine = SancEngine(settings, signer)
    report = engine.analyze(
        ScreeningSnapshot(parties=parties, watchlist=watchlist), "cid-1"
    )
    assert report.correlation_id == "cid-1"
    assert report.party_count == 3
    assert report.clear is False
    assert report.hit_count == 1
    assert report.review_count == 1
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_PROPOSE_ESCALATE_HIT in ids
    assert RB_REVIEW_POTENTIAL in ids
    assert RB_CLEAR_FALSE_POSITIVE in ids
    assert RB_FILE_SAR_REVIEW in ids
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"
        assert p.execution_tool == "runbooks_execute"


def test_outputs_never_leak_party_name(signer, settings, parties, watchlist):
    engine = SancEngine(settings, signer)
    report = engine.analyze(
        ScreeningSnapshot(parties=parties, watchlist=watchlist), "cid-pii"
    )
    dumped = report.model_dump_json(by_alias=True)
    # Raw party names are scoring inputs only and must never appear in outputs.
    assert "party-hit" in dumped
    assert "Zorro Nemo" not in dumped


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
