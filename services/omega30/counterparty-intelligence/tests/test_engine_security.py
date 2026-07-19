"""Tests for the counterparty engine, exposure scoring, concentration, downgrade
detection, runbooks, LICK signing, JWT enforcement, and the upstream fail-closed
path.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest

from cpty.config import Settings
from cpty.engine import CounterpartyEngine
from cpty.exposure import (
    analyze_concentration,
    assess_portfolio,
    notches_downgraded,
)
from cpty.models import CounterpartyStatus
from cpty.runbooks import (
    RB_DIVERSIFY,
    RB_REDUCE_EXPOSURE,
    RB_REVIEW_DOWNGRADE,
    RB_REVIEW_LIMIT,
)
from cpty.security import JwtVerifier, LickSignature, LickSigner, SecurityError
from cpty.upstream import UpstreamClient, UpstreamError


def test_notches_downgraded():
    assert notches_downgraded("A", "BBB") == 3
    assert notches_downgraded("BBB", "A") == -3  # upgrade
    assert notches_downgraded("A", "A") == 0
    assert notches_downgraded("", "A") == 0


def test_counterparty_status(settings, counterparties):
    risks = {r.name: r for r in assess_portfolio(counterparties, settings)[0]}
    assert risks["AlphaBank"].status == CounterpartyStatus.ALERT
    assert risks["AlphaBank"].utilisation == Decimal("1.2")
    assert any(s.signal == "limit-breach" for s in risks["AlphaBank"].signals)
    assert any(s.signal == "rating-downgrade" for s in risks["AlphaBank"].signals)
    assert risks["BetaCorp"].status == CounterpartyStatus.MONITOR
    assert any(s.signal == "near-limit" for s in risks["BetaCorp"].signals)
    assert risks["GammaLtd"].status == CounterpartyStatus.CLEAR


def test_concentration(settings, counterparties):
    metric = analyze_concentration(counterparties, settings)
    assert metric.total_exposure == Decimal("230")
    assert metric.single_name_counterparty == "AlphaBank"
    assert metric.hhi_breach is True
    assert metric.single_name_breach is True
    assert metric.top_n_breach is True


def test_diversified_no_breach(settings, diversified):
    metric = analyze_concentration(diversified, settings)
    assert metric.hhi_breach is False
    assert metric.single_name_breach is False
    assert metric.top_n_breach is False


def test_engine_signed_report_and_proposals(signer, settings, counterparties):
    report = CounterpartyEngine(settings, signer).analyze(
        _snap(counterparties), "cid-1"
    )
    assert report.correlation_id == "cid-1"
    assert report.counterparty_count == 4
    assert report.total_exposure == Decimal("230")
    assert report.clear is False
    assert report.alert_count == 1
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_REDUCE_EXPOSURE in ids  # AlphaBank breach
    assert RB_REVIEW_LIMIT in ids  # BetaCorp near-limit
    assert RB_REVIEW_DOWNGRADE in ids  # AlphaBank downgrade
    assert RB_DIVERSIFY in ids  # portfolio concentration
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"


def test_signature_verifies(signer, settings, counterparties):
    report = CounterpartyEngine(settings, signer).analyze(
        _snap(counterparties), "cid-2"
    )
    signable = report.model_dump(mode="json", by_alias=True, exclude={"lick_signature"})
    sig = report.lick_signature
    assert signer.verify(
        signable,
        LickSignature(
            signature=sig["signature"],
            timestamp=sig["timestamp"],
            nonce=sig["nonce"],
            key_id=sig["keyId"],
        ),
    )


def test_clear_portfolio_no_proposals(signer, settings, diversified):
    report = CounterpartyEngine(settings, signer).analyze(_snap(diversified), "cid-h")
    assert report.clear is True
    assert report.alert_count == 0
    assert report.proposals == []


def test_lick_disabled_without_key():
    s = LickSigner(Settings(lick_allow_dev_key=False))
    assert s.enabled is False
    with pytest.raises(SecurityError) as exc:
        s.sign({"a": 1})
    assert exc.value.code == "LICK_KEY_NOT_PROVISIONED"


def test_jwt_enforced_requires_token():
    with pytest.raises(SecurityError) as exc:
        JwtVerifier(Settings(auth_enforce=True)).verify(None)
    assert exc.value.code == "JWT_MISSING"


def test_upstream_fail_closed():
    client = UpstreamClient(Settings(metrics_api_base_url=None))
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        asyncio.run(client.snapshot("cid"))
    assert exc.value.code == "UPSTREAM_NOT_CONFIGURED"


def test_upstream_parse_snapshot():
    body = {
        "counterparties": [
            {
                "name": "w1",
                "exposure": "500",
                "limit": "1000",
                "rating": "A",
            }
        ]
    }
    snap = UpstreamClient.parse_snapshot(body)
    assert len(snap.counterparties) == 1
    assert snap.counterparties[0].exposure == Decimal("500")


def _snap(counterparties):
    from cpty.models import ExposureSnapshot

    return ExposureSnapshot(counterparties=counterparties)
