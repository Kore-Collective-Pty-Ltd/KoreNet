"""Engine + security tests for Data Quality Intelligence."""

from __future__ import annotations

from decimal import Decimal

import pytest
from dq.dimensions import analyze_dataset, analyze_datasets
from dq.engine import DataQualityEngine
from dq.models import ColumnIssue, DataQualitySnapshot, FreshnessState
from dq.runbooks import (
    RB_BACKFILL,
    RB_DEDUPE,
    RB_REFRESH,
    RB_SCHEMA,
    build_proposals,
)
from dq.security import JwtVerifier, LickSigner, SecurityError


# --------------------------------------------------------------------------
# Dimension scoring
# --------------------------------------------------------------------------
def test_healthy_dataset_scores_high(settings, datasets):
    report = analyze_dataset(datasets[0], settings)
    assert report.freshness_state == FreshnessState.FRESH
    assert report.healthy is True
    assert report.overall_score >= Decimal(str(settings.dataset_fail_score))
    assert report.findings == []


def test_stale_dataset_flagged(settings, datasets):
    report = analyze_dataset(datasets[1], settings)
    assert report.freshness_state == FreshnessState.STALE
    assert report.healthy is False


def test_all_issue_types_detected(settings, datasets):
    report = analyze_dataset(datasets[1], settings)
    issues = {f.issue for f in report.findings}
    # amount -> SCHEMA_DRIFT (severity wins over INCOMPLETE), ref -> DUPLICATE,
    # status -> NULL_SPIKE.
    assert ColumnIssue.SCHEMA_DRIFT in issues
    assert ColumnIssue.DUPLICATE in issues
    assert ColumnIssue.NULL_SPIKE in issues


def test_scores_are_exact_decimal(settings, datasets):
    report = analyze_dataset(datasets[0], settings)
    assert isinstance(report.overall_score, Decimal)
    assert isinstance(report.completeness_score, Decimal)
    # email: 5/1000 null -> completeness 0.995; id: 1.0 -> mean 0.9975.
    assert report.completeness_score == Decimal("0.997500")


def test_reports_sorted_worst_first(settings, datasets):
    reports = analyze_datasets(datasets, settings)
    assert reports[0].overall_score <= reports[-1].overall_score
    assert reports[0].dataset == "transactions"


# --------------------------------------------------------------------------
# Propose-only runbooks
# --------------------------------------------------------------------------
def test_proposals_are_propose_only_with_phrases(settings, datasets):
    reports = analyze_datasets(datasets, settings)
    proposals = build_proposals(reports, settings, "cid-1")
    ids = {p.runbook_id for p in proposals}
    assert RB_REFRESH in ids  # stale transactions
    assert RB_SCHEMA in ids
    assert RB_DEDUPE in ids
    assert RB_BACKFILL in ids
    for p in proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"
        assert p.correlation_id == "cid-1"


def test_healthy_only_yields_no_proposals(settings, datasets):
    reports = analyze_datasets([datasets[0]], settings)
    proposals = build_proposals(reports, settings, "cid-2")
    assert proposals == []


# --------------------------------------------------------------------------
# Engine + LICK signing
# --------------------------------------------------------------------------
def test_engine_signs_report(settings, signer, datasets):
    engine = DataQualityEngine(settings, signer)
    report = engine.analyze(DataQualitySnapshot(datasets=datasets), "cid-3")
    assert report.dataset_count == 2
    assert report.all_healthy is False
    assert report.lick_signature is not None
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"


def test_lick_sign_verify_roundtrip(signer):
    payload = {"a": 1, "b": "x"}
    sig = signer.sign(payload)
    assert signer.verify(payload, sig) is True
    assert signer.verify({"a": 2}, sig) is False


def test_lick_refuses_without_key():
    from dq.config import Settings

    unsigned = LickSigner(Settings(lick_allow_dev_key=False))
    assert unsigned.enabled is False
    with pytest.raises(SecurityError):
        unsigned.sign({"x": 1})


# --------------------------------------------------------------------------
# JWT verifier fail-closed
# --------------------------------------------------------------------------
def test_jwt_not_enforced_allows_anonymous():
    from dq.config import Settings

    v = JwtVerifier(Settings(auth_enforce=False))
    claims = v.verify(None)
    assert claims["sub"] == "anonymous"
    assert claims["verified"] is False


def test_jwt_enforced_missing_token_fails_closed():
    from dq.config import Settings

    v = JwtVerifier(Settings(auth_enforce=True))
    with pytest.raises(SecurityError) as exc:
        v.verify(None)
    assert exc.value.code == "JWT_MISSING"


def test_jwt_enforced_without_key_fails_closed():
    from dq.config import Settings

    v = JwtVerifier(Settings(auth_enforce=True))
    with pytest.raises(SecurityError) as exc:
        v.verify("some.token.value")
    assert exc.value.code == "JWT_KEY_NOT_PROVISIONED"
