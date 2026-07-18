"""Tests for the data-quality engine, checks (freshness/completeness/null/dup/
schema-drift), propose-only runbooks, LICK signing, JWT enforcement, and the
upstream fail-closed path.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from dq.checks import analyze_datasets
from dq.config import Settings
from dq.engine import QualityEngine
from dq.models import (
    ColumnProfile,
    DatasetProfile,
    FindingKind,
    FreshnessState,
    QualitySnapshot,
    QualityState,
)
from dq.runbooks import (
    RB_BACKFILL,
    RB_DEDUP,
    RB_NULLS,
    RB_QUARANTINE,
    RB_SCHEMA,
)
from dq.security import JwtVerifier, LickSignature, LickSigner, SecurityError
from dq.upstream import UpstreamClient, UpstreamError


def _snap(datasets):
    return QualitySnapshot(datasets=datasets)


def test_dataset_states(settings, datasets):
    by = {d.dataset: d for d in analyze_datasets(datasets, settings)}
    assert by["orders"].freshness_state == FreshnessState.STALE
    assert by["orders"].state == QualityState.FAILING
    assert by["customers"].duplicate_ratio == Decimal("0.05")
    assert by["customers"].state == QualityState.FAILING
    assert by["accounts"].schema_drift.has_drift is True
    assert "phone" in by["accounts"].schema_drift.added_columns
    assert "id" in by["accounts"].schema_drift.type_changed
    assert by["ledger"].completeness == Decimal("0.95")
    assert by["ledger"].null_ratio == Decimal("0.1")
    assert by["regions"].state == QualityState.HEALTHY
    assert by["regions"].findings == []


def test_finding_kinds(settings, datasets):
    by = {d.dataset: d for d in analyze_datasets(datasets, settings)}
    assert {f.kind for f in by["orders"].findings} == {FindingKind.FRESHNESS}
    assert {f.kind for f in by["customers"].findings} == {FindingKind.DUPLICATE_ANOMALY}
    assert {f.kind for f in by["accounts"].findings} == {FindingKind.SCHEMA_DRIFT}
    assert {f.kind for f in by["ledger"].findings} == {
        FindingKind.COMPLETENESS,
        FindingKind.NULL_ANOMALY,
    }


def test_freshness_at_risk_and_unknown(settings):
    at_risk = DatasetProfile(
        name="warn",
        rowCount=10,
        lastUpdated=datetime.now(timezone.utc) - timedelta(minutes=50),
        freshnessSlaMinutes=60,
        columns=[ColumnProfile(name="c", nullCount=0)],
    )
    unknown = DatasetProfile(name="nolast", rowCount=10, freshnessSlaMinutes=60)
    result = {d.dataset: d for d in analyze_datasets([at_risk, unknown], settings)}
    assert result["warn"].freshness_state == FreshnessState.AT_RISK
    assert result["nolast"].freshness_state == FreshnessState.UNKNOWN


def test_engine_signed_report_and_proposals(signer, settings, datasets):
    engine = QualityEngine(settings, signer)
    report = engine.analyze(_snap(datasets), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.dataset_count == 5
    assert report.all_datasets_healthy is False
    assert report.failing_count == 4
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_BACKFILL in ids  # orders (stale)
    assert RB_DEDUP in ids  # customers (dups)
    assert RB_SCHEMA in ids  # accounts (drift)
    assert RB_QUARANTINE in ids  # ledger (incomplete)
    assert RB_NULLS in ids  # ledger (null ratio 10% = HIGH)
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"


def test_healthy_snapshot_no_proposals(signer, settings, healthy_dataset):
    report = QualityEngine(settings, signer).analyze(_snap([healthy_dataset]), "cid-h")
    assert report.all_datasets_healthy is True
    assert report.failing_count == 0
    assert report.proposals == []


def test_signature_verifies(signer, settings, datasets):
    report = QualityEngine(settings, signer).analyze(_snap(datasets), "cid-3")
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
    client = UpstreamClient(Settings(profiles_api_base_url=None))
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        asyncio.run(client.snapshot("cid"))
    assert exc.value.code == "UPSTREAM_NOT_CONFIGURED"


def test_upstream_parse_snapshot():
    body = {
        "datasets": [
            {
                "name": "x",
                "rowCount": 10,
                "duplicateCount": 0,
                "columns": [{"name": "c", "nullCount": 0, "dataType": "int"}],
            }
        ]
    }
    snap = UpstreamClient.parse_snapshot(body)
    assert len(snap.datasets) == 1
    assert snap.datasets[0].name == "x"
