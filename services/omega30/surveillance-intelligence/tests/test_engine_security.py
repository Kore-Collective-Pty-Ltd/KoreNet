"""Engine + security tests for Market Abuse Surveillance Intelligence.

Covers deterministic pattern detection (wash / spoofing / clean), scoring/status
bands, PROPOSE-ONLY runbook generation, LICK signature presence + verification,
and fail-closed signing when no key is provisioned.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from surv.config import Settings
from surv.engine import SurvEngine
from surv.models import OrderFlowSnapshot, ParticipantStatus
from surv.patterns import assess_participants
from surv.runbooks import (
    RB_ESCALATE,
    RB_INVESTIGATE_CROSS,
    RB_PROPOSE_STOR,
)
from surv.security import LickSigner, SecurityError


def _by_account(alerts):
    return {a.account: a for a in alerts}


def test_wash_trade_detected(participants, settings):
    alerts = _by_account(assess_participants(participants, settings))
    wash = alerts["p-wash"]
    assert any(h.pattern == "wash-trade" for h in wash.patterns)
    # W_WASH=60 == alert_score -> ALERT
    assert wash.status == ParticipantStatus.ALERT


def test_spoofing_detected(participants, settings):
    alerts = _by_account(assess_participants(participants, settings))
    spoof = alerts["p-spoof"]
    assert any(h.pattern == "spoofing" for h in spoof.patterns)
    assert spoof.score >= settings.monitor_score


def test_clean_participant_is_clear(participants, settings):
    alerts = _by_account(assess_participants(participants, settings))
    clean = alerts["p-clean"]
    assert clean.patterns == []
    assert clean.status == ParticipantStatus.CLEAR


def test_engine_report_signed_and_counts(participants, signer, settings):
    engine = SurvEngine(settings, signer)
    report = engine.analyze(OrderFlowSnapshot(participants=participants), "c0rr-1")
    assert report.participant_count == 3
    assert report.lick_signature is not None
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"
    # signature verifies over the unsigned envelope
    signable = report.model_dump(mode="json", by_alias=True, exclude={"lick_signature"})
    from surv.security import LickSignature

    sig = LickSignature(
        signature=report.lick_signature["signature"],
        timestamp=report.lick_signature["timestamp"],
        nonce=report.lick_signature["nonce"],
        key_id=report.lick_signature["keyId"],
    )
    assert signer.verify(signable, sig) is True


def test_propose_only_runbooks(participants, signer, settings):
    engine = SurvEngine(settings, signer)
    report = engine.analyze(OrderFlowSnapshot(participants=participants), "c0rr-2")
    ids = {p.runbook_id for p in report.proposals}
    # wash participant is ALERT + severe -> escalate + cross-account investigate + STOR
    assert RB_ESCALATE in ids
    assert RB_INVESTIGATE_CROSS in ids
    assert RB_PROPOSE_STOR in ids
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"
        assert p.execution_tool == "runbooks_execute"


def test_lick_fail_closed_without_key():
    settings = Settings(lick_allow_dev_key=False, lick_key=None)
    signer = LickSigner(settings)
    assert signer.enabled is False
    with pytest.raises(SecurityError):
        signer.sign({"any": "payload"})


def test_large_order_qty_is_decimal(settings):
    assert isinstance(settings.large_order_qty, Decimal)
