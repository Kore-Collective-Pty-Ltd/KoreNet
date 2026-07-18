"""Tests for the data-quality engine, checks, schema drift, runbooks, LICK
signing, JWT enforcement, and the upstream fail-closed path.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from dq.checks import detect_schema_drift, score_datasets
from dq.config import Settings
from dq.engine import QualityEngine
from dq.models import DatasetStatus, DimensionStatus, QualitySnapshot
from dq.runbooks import RB_BACKFILL, RB_DEDUPE, RB_QUARANTINE, RB_SCHEMA_RECONCILE
from dq.security import JwtVerifier, LickSigner, SecurityError
from dq.upstream import UpstreamClient, UpstreamError


def test_dataset_states(settings, datasets):
    by = {d.name: d for d in score_datasets(datasets, settings)}
    assert by["customers"].status == DatasetStatus.HEALTHY
    assert by["orders"].status == DatasetStatus.FAILING
    assert by["events"].status == DatasetStatus.DEGRADED


def test_dimension_statuses(settings, datasets):
    by = {d.name: d for d in score_datasets(datasets, settings)}
    orders = by["orders"]
    assert orders.freshness.status == DimensionStatus.FAIL
    assert orders.completeness.status == DimensionStatus.FAIL
    assert orders.volume.status == DimensionStatus.FAIL
    assert orders.dedupe.status == DimensionStatus.FAIL
    assert orders.schema_check.status == DimensionStatus.FAIL
    assert by["customers"].completeness.status == DimensionStatus.PASS
    assert by["events"].schema_check.status == DimensionStatus.FAIL


def test_exact_scores(settings, datasets):
    by = {d.name: d for d in score_datasets(datasets, settings)}
    assert by["orders"].quality_score == Decimal("0.42")
    assert by["events"].quality_score == Decimal("0.8998")


def test_schema_drift_detection(datasets):
    orders = next(d for d in datasets if d.name == "orders")
    drift = detect_schema_drift(orders.columns, orders.expected_columns)
    assert "amount" in drift.removed_required
    assert drift.has_drift is True

    events = next(d for d in datasets if d.name == "events")
    edrift = detect_schema_drift(events.columns, events.expected_columns)
    assert "ts:timestamp->string" in edrift.type_changed


def test_engine_signed_report_and_proposals(signer, settings, datasets):
    engine = QualityEngine(settings, signer)
    report = engine.analyze(QualitySnapshot(datasets=datasets), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.dataset_count == 3
    assert report.all_datasets_healthy is False
    assert report.failing_count == 1
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_QUARANTINE in ids
    assert RB_SCHEMA_RECONCILE in ids
    assert RB_DEDUPE in ids
    assert RB_BACKFILL in ids
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"


def test_lick_sign_and_verify(signer):
    payload = {"a": 1, "b": "two"}
    sig = signer.sign(payload)
    assert sig.to_dict()["algorithm"] == "HMAC-SHA256"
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
