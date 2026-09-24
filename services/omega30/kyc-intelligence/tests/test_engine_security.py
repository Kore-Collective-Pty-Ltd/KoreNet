"""Engine, lifecycle, runbook, and security tests for kyc-intelligence."""

from __future__ import annotations

from decimal import Decimal

import pytest
from kyc.config import Settings
from kyc.engine import KycEngine
from kyc.lifecycle import assess_cases
from kyc.models import CaseStatus, KycSnapshot, RiskRating, Severity
from kyc.runbooks import (
    RB_INITIATE_EDD,
    RB_REQUEST_DOCUMENT,
    RB_SCHEDULE_REVIEW,
    propose,
)
from kyc.security import LickSigner, SecurityError, new_correlation_id


def _by_customer(assessments):
    return {a.customer: a for a in assessments}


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


def test_review_cycle_by_rating(settings: Settings):
    assert settings.review_cycle_days("HIGH") == 365
    assert settings.review_cycle_days("MEDIUM") == 730
    assert settings.review_cycle_days("LOW") == 1095


def test_edd_dominates(settings: Settings, snapshot):
    a = _by_customer(assess_cases(snapshot.cases, settings))["cust-edd"]
    assert a.status == CaseStatus.EDD_REQUIRED
    assert a.severity == Severity.CRITICAL


def test_review_overdue_and_due(settings: Settings, snapshot):
    a = _by_customer(assess_cases(snapshot.cases, settings))
    assert a["cust-review-overdue"].status == CaseStatus.REVIEW_OVERDUE
    assert a["cust-review-overdue"].severity == Severity.CRITICAL
    assert a["cust-review-due"].status == CaseStatus.REVIEW_DUE
    assert a["cust-review-due"].severity == Severity.WARNING
    assert isinstance(a["cust-review-due"].review_progress, Decimal)


def test_doc_expiry_states(settings: Settings, snapshot):
    a = _by_customer(assess_cases(snapshot.cases, settings))
    assert a["cust-doc-expired"].status == CaseStatus.DOC_EXPIRED
    assert a["cust-doc-expired"].severity == Severity.CRITICAL
    assert a["cust-doc-expiring"].status == CaseStatus.DOC_EXPIRING
    assert a["cust-doc-expiring"].severity == Severity.WARNING


def test_risk_elevated_flag_but_ok(settings: Settings, snapshot):
    a = _by_customer(assess_cases(snapshot.cases, settings))["cust-risk-elevated"]
    assert a.status == CaseStatus.OK
    assert a.risk_elevated is True


def test_healthy_case(settings: Settings, snapshot):
    a = _by_customer(assess_cases(snapshot.cases, settings))["cust-ok"]
    assert a.status == CaseStatus.OK
    assert a.severity == Severity.OK


def test_never_reviewed_is_overdue(settings: Settings):
    from kyc.models import KycCase

    a = assess_cases(
        [KycCase(customer="c", riskRating=RiskRating.LOW, lastReviewedDaysAgo=None)],
        settings,
    )[0]
    assert a.status == CaseStatus.REVIEW_OVERDUE


def test_proposals_map_to_correct_runbooks(settings: Settings, snapshot):
    assessments = assess_cases(snapshot.cases, settings)
    proposals = propose(assessments, new_correlation_id())
    ids = {p.runbook_id for p in proposals}
    assert RB_INITIATE_EDD in ids
    assert RB_REQUEST_DOCUMENT in ids
    assert RB_SCHEDULE_REVIEW in ids
    for p in proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"


def test_engine_builds_signed_report(signer: LickSigner, settings: Settings, snapshot):
    engine = KycEngine(settings, signer)
    report = engine.build_report(snapshot, new_correlation_id())
    assert report.case_count == 7
    assert report.edd_required_count == 1
    assert report.review_overdue_count == 1
    assert report.review_due_count == 1
    assert report.doc_expired_count == 1
    assert report.doc_expiring_count == 1
    assert report.worst_severity == Severity.CRITICAL
    assert report.clear is False
    assert report.lick_signature is not None
    signable = report.model_dump(mode="json", by_alias=True, exclude={"lick_signature"})
    from kyc.security import LickSignature

    sig = LickSignature(
        signature=report.lick_signature["signature"],
        timestamp=report.lick_signature["timestamp"],
        nonce=report.lick_signature["nonce"],
        key_id=report.lick_signature["keyId"],
    )
    assert signer.verify(signable, sig) is True


def test_empty_snapshot_is_clear(signer: LickSigner, settings: Settings):
    engine = KycEngine(settings, signer)
    report = engine.build_report(KycSnapshot(cases=[]), new_correlation_id())
    assert report.case_count == 0
    assert report.clear is True
    assert report.worst_severity == Severity.OK
    assert report.proposals == []
