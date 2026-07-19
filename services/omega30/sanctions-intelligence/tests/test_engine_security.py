"""Engine, domain, security and fail-closed tests for the sanctions service."""

from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest

from sanc import sanc as domain
from sanc.config import Settings
from sanc.engine import SanctionsEngine
from sanc.models import ScreeningSubject, SubjectStatus, WatchlistBatch, WatchlistEntry
from sanc.runbooks import (
    RB_CLEAR_FALSE_POSITIVE,
    RB_ESCALATE_TRUE_MATCH,
    RB_REFRESH_WATCHLIST,
    RB_TUNE_FUZZY_THRESHOLD,
)
from sanc.security import JwtVerifier, LickSigner, SecurityError
from sanc.upstream import UpstreamClient, UpstreamError


def _screen_map(batch: WatchlistBatch, settings: Settings):
    return {s.subject_id: s for s in domain.screen_subjects(batch, settings)}


def test_subject_statuses(batch: WatchlistBatch, settings: Settings) -> None:
    screens = _screen_map(batch, settings)
    assert screens["SUB-HIT"].status is SubjectStatus.HIT
    assert screens["SUB-REVIEW"].status is SubjectStatus.REVIEW
    assert screens["SUB-FUZZY"].status is SubjectStatus.REVIEW
    assert screens["SUB-FP"].status is SubjectStatus.CLEAR
    assert screens["SUB-CLEAR"].status is SubjectStatus.CLEAR


def test_exact_tier_and_active_hit(batch: WatchlistBatch, settings: Settings) -> None:
    screens = _screen_map(batch, settings)
    top = screens["SUB-HIT"].matches[0]
    assert top.match_tier == "EXACT"
    assert top.on_active_list is True
    assert top.score == Decimal("1.0000")
    assert top.disambiguated is False


def test_fuzzy_tier_in_review_band(batch: WatchlistBatch, settings: Settings) -> None:
    screens = _screen_map(batch, settings)
    top = screens["SUB-FUZZY"].matches[0]
    assert top.match_tier == "FUZZY"
    assert settings.review_threshold <= top.score < settings.match_threshold


def test_alias_tier_match(settings: Settings) -> None:
    entry = WatchlistEntry(
        listSource="OFAC-SDN",
        entryId="SDN-9001",
        name="Vladimir Petrov",
        aliases=["Vlad Petrov"],
        active=True,
        publishedHoursAgo=1,
    )
    subject = ScreeningSubject(subjectId="SUB-ALIAS", name="Vlad Petrov")
    screen = domain.screen_subject(subject, [entry], settings)
    assert screen.matches
    assert screen.matches[0].match_tier == "ALIAS"


def test_dob_disambiguation_downgrades_false_positive(
    batch: WatchlistBatch, settings: Settings
) -> None:
    screens = _screen_map(batch, settings)
    fp = screens["SUB-FP"]
    assert fp.status is SubjectStatus.CLEAR
    assert fp.disambiguated_count == 1
    disambiguated = [m for m in fp.matches if m.disambiguated]
    assert disambiguated
    assert "dob" in disambiguated[0].disambiguation_reason.lower()


def test_disambiguation_disabled_keeps_hit() -> None:
    disabled = Settings(lick_allow_dev_key=True, dob_disambiguation=False)
    entry = WatchlistEntry(
        listSource="EU-CFSP",
        entryId="EU-3001",
        name="William Turner",
        dob="1980-01-01",
        country="GB",
        active=True,
        publishedHoursAgo=1,
    )
    subject = ScreeningSubject(
        subjectId="SUB-FP", name="William Turner", dob="1990-12-31", country="GB"
    )
    screen = domain.screen_subject(subject, [entry], disabled)
    assert screen.status is SubjectStatus.HIT
    assert screen.disambiguated_count == 0


def test_list_freshness_detection(batch: WatchlistBatch, settings: Settings) -> None:
    freshness = {f.list_source: f for f in domain.list_freshness(batch.entries, settings)}
    assert freshness["EU-CFSP"].stale is True
    assert freshness["OFAC-SDN"].stale is False
    assert freshness["UN-CONSOLIDATED"].stale is False
    assert freshness["OFAC-SDN"].entry_count == 2


def test_signed_report_and_all_runbooks(
    batch: WatchlistBatch, settings: Settings, signer: LickSigner
) -> None:
    engine = SanctionsEngine(settings, signer)
    report = engine.analyze(batch, "corr-report-1")
    assert report.all_clear is False
    assert report.hit_count == 1
    assert report.review_count == 2
    assert report.stale_list_count == 1
    assert report.subject_count == 5
    assert report.lick_signature is not None
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    proposal_ids = {p.runbook_id for p in report.proposals}
    assert RB_ESCALATE_TRUE_MATCH in proposal_ids
    assert RB_TUNE_FUZZY_THRESHOLD in proposal_ids
    assert RB_CLEAR_FALSE_POSITIVE in proposal_ids
    assert RB_REFRESH_WATCHLIST in proposal_ids
    for proposal in report.proposals:
        assert proposal.confirmation_phrase == (
            f"CONFIRM RUNBOOK EXECUTION: {proposal.runbook_id}"
        )
        assert proposal.execution_tool == "runbooks_execute"


def test_lick_sign_verify_roundtrip(signer: LickSigner) -> None:
    payload = {"a": 1, "b": "two"}
    signature = signer.sign(payload)
    assert signature.to_dict()["algorithm"] == "HMAC-SHA256"
    assert signer.verify(payload, signature)
    tampered = dict(payload)
    tampered["a"] = 2
    assert not signer.verify(tampered, signature)


def test_lick_disabled_refuses_to_sign() -> None:
    settings = Settings(lick_key="", lick_allow_dev_key=False)
    signer = LickSigner(settings)
    assert signer.enabled is False
    with pytest.raises(SecurityError) as exc:
        signer.sign({"a": 1})
    assert exc.value.http_status == 503


def test_jwt_enforced_missing_token_raises() -> None:
    settings = Settings(auth_enforce=True, jwt_public_key="dummy")
    verifier = JwtVerifier(settings)
    with pytest.raises(SecurityError) as exc:
        verifier.verify(None)
    assert exc.value.http_status == 401


def test_jwt_not_enforced_returns_anonymous() -> None:
    settings = Settings(auth_enforce=False)
    verifier = JwtVerifier(settings)
    claims = verifier.verify(None)
    assert claims["sub"] == "anonymous"
    assert claims["verified"] is False


def test_upstream_not_configured_fails_closed() -> None:
    settings = Settings(watchlist_api_base_url="")
    client = UpstreamClient(settings)
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        asyncio.run(client.batch("corr-x"))
    assert exc.value.http_status == 503


def test_upstream_parse_rejects_malformed() -> None:
    with pytest.raises(UpstreamError) as exc:
        UpstreamClient.parse_batch(["not", "an", "object"])
    assert exc.value.code == "UPSTREAM_MALFORMED"
