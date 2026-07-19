"""Engine, liquidity-scoring, runbook, and security tests."""

from __future__ import annotations

from decimal import Decimal

import pytest
from liq.config import Settings
from liq.engine import LiquidityEngine
from liq.liquidity import assess_positions
from liq.models import LiquiditySnapshot, PositionStatus, Severity
from liq.runbooks import (
    RB_INTRADAY_BUFFER,
    RB_RAISE_HQLA,
    RB_TERM_FUNDING,
    propose,
)
from liq.security import LickSigner, SecurityError, new_correlation_id


def _by_entity(assessments):
    return {a.entity: a for a in assessments}


def test_correlation_id_is_uuid_v4():
    cid = new_correlation_id()
    assert len(cid) == 36 and cid.count("-") == 4


def test_lick_signer_disabled_without_key_fails_closed():
    signer = LickSigner(Settings(lick_allow_dev_key=False))
    assert signer.enabled is False
    with pytest.raises(SecurityError) as exc:
        signer.sign({"a": 1})
    assert exc.value.code == "LICK_KEY_NOT_PROVISIONED"


def test_lick_sign_and_verify_roundtrip(signer: LickSigner):
    payload = {"report": "x", "n": 5}
    sig = signer.sign(payload)
    assert signer.verify(payload, sig) is True
    tampered = dict(payload)
    tampered["n"] = 6
    assert signer.verify(tampered, sig) is False


def test_lcr_breach(settings: Settings, snapshot):
    a = _by_entity(assess_positions(snapshot.positions, settings))["bank-lcr-breach"]
    assert a.status == PositionStatus.BREACH
    assert a.severity == Severity.CRITICAL
    assert a.lcr == Decimal("0.8000")
    assert any(s.signal == "LCR_BREACH" for s in a.signals)


def test_lcr_at_risk(settings: Settings, snapshot):
    a = _by_entity(assess_positions(snapshot.positions, settings))["bank-lcr-atrisk"]
    assert a.status == PositionStatus.AT_RISK
    assert a.severity == Severity.WARNING
    assert any(s.signal == "LCR_AT_RISK" for s in a.signals)


def test_nsfr_breach_with_funding_gap(settings: Settings, snapshot):
    a = _by_entity(assess_positions(snapshot.positions, settings))["bank-nsfr-breach"]
    assert a.status == PositionStatus.BREACH
    assert a.nsfr == Decimal("0.9000")
    assert a.funding_gap == Decimal("10")


def test_intraday_breach(settings: Settings, snapshot):
    a = _by_entity(assess_positions(snapshot.positions, settings))["bank-intraday"]
    assert a.status == PositionStatus.BREACH
    assert a.intraday_utilisation == Decimal("1.2000")
    assert any(s.signal == "INTRADAY_BREACH" for s in a.signals)


def test_healthy_position(settings: Settings, snapshot):
    a = _by_entity(assess_positions(snapshot.positions, settings))["bank-ok"]
    assert a.status == PositionStatus.OK
    assert a.severity == Severity.OK


def test_ratios_are_decimal(settings: Settings, snapshot):
    for a in assess_positions(snapshot.positions, settings):
        if a.lcr is not None:
            assert isinstance(a.lcr, Decimal)
        if a.nsfr is not None:
            assert isinstance(a.nsfr, Decimal)


def test_proposals_map_to_runbooks(settings: Settings, snapshot):
    proposals = propose(
        assess_positions(snapshot.positions, settings), new_correlation_id()
    )
    ids = {p.runbook_id for p in proposals}
    assert RB_RAISE_HQLA in ids
    assert RB_TERM_FUNDING in ids
    assert RB_INTRADAY_BUFFER in ids
    for p in proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"


def test_engine_builds_signed_report(signer: LickSigner, settings: Settings, snapshot):
    engine = LiquidityEngine(settings, signer)
    report = engine.build_report(snapshot, new_correlation_id())
    assert report.position_count == 5
    assert report.breach_count == 3
    assert report.at_risk_count == 1
    assert report.worst_severity == Severity.CRITICAL
    assert report.clear is False
    assert report.lick_signature is not None
    signable = report.model_dump(mode="json", by_alias=True, exclude={"lick_signature"})
    from liq.security import LickSignature

    sig = LickSignature(
        signature=report.lick_signature["signature"],
        timestamp=report.lick_signature["timestamp"],
        nonce=report.lick_signature["nonce"],
        key_id=report.lick_signature["keyId"],
    )
    assert signer.verify(signable, sig) is True


def test_empty_snapshot_is_clear(signer: LickSigner, settings: Settings):
    engine = LiquidityEngine(settings, signer)
    report = engine.build_report(LiquiditySnapshot(positions=[]), new_correlation_id())
    assert report.position_count == 0
    assert report.clear is True
    assert report.worst_severity == Severity.OK
    assert report.proposals == []
