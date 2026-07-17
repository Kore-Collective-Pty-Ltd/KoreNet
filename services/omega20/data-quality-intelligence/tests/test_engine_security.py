"""Tests for the DQ engine, freshness, completeness, column quality, schema
drift, propose-only runbooks, LICK signing, JWT enforcement, and upstream.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest
from dq.config import Settings
from dq.engine import DataQualityEngine
from dq.freshness import analyze_freshness
from dq.models import ColumnQualityState, DataQualitySnapshot, Severity
from dq.quality import analyze_columns, analyze_completeness, analyze_schema_drift
from dq.runbooks import (
    RB_COMPLETENESS,
    RB_FRESHNESS,
    RB_QUARANTINE,
    RB_SCHEMA_DRIFT,
)
from dq.security import JwtVerifier, LickSignature, LickSigner, SecurityError
from dq.upstream import UpstreamClient, UpstreamError


def _snap(datasets):
    return DataQualitySnapshot(datasets=datasets)


def test_freshness(settings, datasets):
    by = {f.dataset: f for f in analyze_freshness(datasets, settings)}
    assert by["orders"].age_minutes == Decimal("180.00")
    assert by["orders"].staleness_ratio == Decimal("3")
    assert by["orders"].stale is True
    assert by["orders"].severity == Severity.CRITICAL
    assert by["customers"].stale is False


def test_completeness(settings, datasets):
    by = {c.dataset: c for c in analyze_completeness(datasets, settings)}
    assert by["orders"].completeness_ratio == Decimal("0.9")
    assert by["orders"].incomplete is True
    assert by["customers"].incomplete is False


def test_column_quality(settings, datasets):
    cols = {(c.dataset, c.column): c for c in analyze_columns(datasets, settings)}
    # id: dup_ratio = 1 - 800/900 = 0.111 -> DUP_ANOMALY CRITICAL
    idc = cols[("orders", "id")]
    assert idc.state == ColumnQualityState.DUP_ANOMALY
    assert idc.severity == Severity.CRITICAL
    # email: null_ratio 0.222 -> NULL_ANOMALY HIGH
    em = cols[("orders", "email")]
    assert em.state == ColumnQualityState.NULL_ANOMALY
    assert em.severity == Severity.HIGH
    # customers healthy
    assert cols[("customers", "id")].state == ColumnQualityState.HEALTHY
    assert cols[("customers", "name")].state == ColumnQualityState.HEALTHY


def test_schema_drift(datasets):
    drift = analyze_schema_drift(datasets)
    assert len(drift) == 1
    assert drift[0].dataset == "orders"
    assert drift[0].column == "amount"
    assert drift[0].expected_dtype == "decimal"
    assert drift[0].actual_dtype == "string"


def test_engine_signed_report_and_proposals(signer, settings, datasets):
    engine = DataQualityEngine(settings, signer)
    report = engine.analyze(_snap(datasets), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.dataset_count == 2
    assert report.all_healthy is False
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_FRESHNESS in ids
    assert RB_COMPLETENESS in ids
    assert RB_SCHEMA_DRIFT in ids
    assert RB_QUARANTINE in ids
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"

    # Quarantine is deduped to one per dataset.
    q_targets = [p.target for p in report.proposals if p.runbook_id == RB_QUARANTINE]
    assert q_targets == ["orders"]


def test_healthy_snapshot_no_proposals(signer, settings, datasets):
    engine = DataQualityEngine(settings, signer)
    report = engine.analyze(_snap([datasets[1]]), "cid-h")  # customers only
    assert report.all_healthy is True
    assert report.proposals == []


def test_signature_verifies(signer, settings, datasets):
    report = DataQualityEngine(settings, signer).analyze(_snap(datasets), "cid-3")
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
    client = UpstreamClient(Settings(profile_api_base_url=None))
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        asyncio.run(client.snapshot("cid"))
    assert exc.value.code == "UPSTREAM_NOT_CONFIGURED"


def test_upstream_parse_snapshot():
    body = {
        "datasets": [
            {
                "dataset": "d1",
                "rowCount": 10,
                "expectedRowCount": 10,
                "expectedIntervalMinutes": 60,
                "columns": [
                    {
                        "name": "c1",
                        "dtype": "int",
                        "totalCount": 10,
                        "nullCount": 0,
                        "distinctCount": 10,
                        "isKey": True,
                    }
                ],
            }
        ]
    }
    snap = UpstreamClient.parse_snapshot(body)
    assert len(snap.datasets) == 1
    assert snap.datasets[0].row_count == 10
    assert snap.datasets[0].columns[0].is_key is True
