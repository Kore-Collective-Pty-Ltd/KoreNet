"""Unit tests for coverage scoring, gap detection, runbooks, engine and security.

These tests assert exact Decimal coverage scores, deterministic status classification,
gap severities, orphan detection, propose-only runbook shaping, report aggregates, and
the fail-closed security behaviour of the LICK signer, JWT verifier and upstream client.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal
from typing import List

import pytest

from obs.config import Settings
from obs.coverage import compute_coverage
from obs.engine import ObsEngine
from obs.gaps import detect_gaps
from obs.models import (
    CoverageStatus,
    GapType,
    ObservabilityEntity,
    ObservabilityInventory,
    Severity,
)
from obs.runbooks import build_proposals
from obs.security import JwtVerifier, LickSigner, SecurityError
from obs.upstream import UpstreamClient, UpstreamError


# --------------------------------------------------------------------------- #
# Coverage scoring
# --------------------------------------------------------------------------- #
def test_coverage_scores_exact(settings: Settings, entities: List[ObservabilityEntity]) -> None:
    coverage = {c.entity_name: c for c in compute_coverage(entities, settings)}

    assert coverage["checkout-api"].coverage_score == Decimal("1.0000")
    assert coverage["search-svc"].coverage_score == Decimal("0.7500")
    assert coverage["batch-worker"].coverage_score == Decimal("0.4500")
    assert coverage["orphan-svc"].coverage_score == Decimal("0.2500")


def test_coverage_scores_are_decimal(settings: Settings, entities: List[ObservabilityEntity]) -> None:
    for item in compute_coverage(entities, settings):
        assert isinstance(item.coverage_score, Decimal)


def test_status_classification(settings: Settings, entities: List[ObservabilityEntity]) -> None:
    coverage = {c.entity_name: c for c in compute_coverage(entities, settings)}

    assert coverage["checkout-api"].status == CoverageStatus.HEALTHY
    assert coverage["search-svc"].status == CoverageStatus.DEGRADED
    assert coverage["batch-worker"].status == CoverageStatus.FAILING
    assert coverage["orphan-svc"].status == CoverageStatus.FAILING


def test_coverage_sorted_worst_first(settings: Settings, entities: List[ObservabilityEntity]) -> None:
    ordered = [c.entity_name for c in compute_coverage(entities, settings)]
    assert ordered[0] == "orphan-svc"
    assert ordered[-1] == "checkout-api"


def test_pillars_present_count(settings: Settings, entities: List[ObservabilityEntity]) -> None:
    coverage = {c.entity_name: c for c in compute_coverage(entities, settings)}
    assert coverage["checkout-api"].pillars.pillars_present == 3
    assert coverage["search-svc"].pillars.pillars_present == 3
    assert coverage["batch-worker"].pillars.pillars_present == 2
    assert coverage["orphan-svc"].pillars.pillars_present == 0


# --------------------------------------------------------------------------- #
# Gap detection
# --------------------------------------------------------------------------- #
def _gaps_for(gaps, entity_name):
    return [g for g in gaps if g.entity_name == entity_name]


def test_healthy_entity_has_no_gaps(settings: Settings, entities: List[ObservabilityEntity]) -> None:
    gaps = detect_gaps(entities, settings)
    assert _gaps_for(gaps, "checkout-api") == []


def test_alerting_blindspot_detected(settings: Settings, entities: List[ObservabilityEntity]) -> None:
    gaps = _gaps_for(detect_gaps(entities, settings), "search-svc")
    kinds = {(g.gap_type, g.severity) for g in gaps}
    assert (GapType.ALERTING_BLINDSPOT, Severity.HIGH) in kinds
    assert (GapType.DASHBOARD_GAP, Severity.LOW) in kinds


def test_tier1_blindspot_is_critical(settings: Settings, entities: List[ObservabilityEntity]) -> None:
    gaps = _gaps_for(detect_gaps(entities, settings), "batch-worker")
    kinds = {(g.gap_type, g.severity) for g in gaps}
    assert (GapType.MISSING_PILLAR, Severity.HIGH) in kinds  # traces, tier1 non-blind
    assert (GapType.ALERTING_BLINDSPOT, Severity.CRITICAL) in kinds
    assert (GapType.DASHBOARD_GAP, Severity.MEDIUM) in kinds
    assert (GapType.PROBE_GAP, Severity.MEDIUM) in kinds


def test_missing_pillar_detected_for_blind_entity(
    settings: Settings, entities: List[ObservabilityEntity]
) -> None:
    gaps = _gaps_for(detect_gaps(entities, settings), "orphan-svc")
    missing = {g.pillar for g in gaps if g.gap_type == GapType.MISSING_PILLAR}
    assert missing == {"traces", "metrics", "logs"}
    for g in gaps:
        if g.gap_type == GapType.MISSING_PILLAR:
            assert g.severity == Severity.HIGH  # blind + not tier1


def test_orphan_signal_detected(settings: Settings, entities: List[ObservabilityEntity]) -> None:
    gaps = _gaps_for(detect_gaps(entities, settings), "orphan-svc")
    kinds = {g.gap_type for g in gaps}
    assert GapType.ORPHAN_SIGNAL in kinds
    # a blind entity emits no telemetry, so there must be no alerting blindspot
    assert GapType.ALERTING_BLINDSPOT not in kinds


def test_gaps_sorted_critical_first(settings: Settings, entities: List[ObservabilityEntity]) -> None:
    gaps = detect_gaps(entities, settings)
    severities = [g.severity for g in gaps]
    order = {Severity.CRITICAL: 0, Severity.HIGH: 1, Severity.MEDIUM: 2, Severity.LOW: 3}
    numeric = [order[s] for s in severities]
    assert numeric == sorted(numeric)


# --------------------------------------------------------------------------- #
# Runbook proposals (propose-only)
# --------------------------------------------------------------------------- #
def test_proposals_shape_and_phrases(settings: Settings, entities: List[ObservabilityEntity]) -> None:
    gaps = detect_gaps(entities, settings)
    proposals = build_proposals(gaps, settings, "corr-123")

    by_target = {}
    for p in proposals:
        by_target.setdefault(p.target, set()).add(p.runbook_id)

    assert by_target["batch-worker"] == {
        "RB-OBS-ADD-TRACING-001",
        "RB-OBS-ADD-ALERT-RULE-001",
        "RB-OBS-ADD-DASHBOARD-001",
    }
    assert by_target["orphan-svc"] == {
        "RB-OBS-ADD-TRACING-001",
        "RB-OBS-BACKFILL-LOGS-001",
    }
    for p in proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"
        assert p.execution_tool == "runbooks_execute"
        assert p.correlation_id == "corr-123"


def test_proposals_are_deduplicated(settings: Settings, entities: List[ObservabilityEntity]) -> None:
    gaps = detect_gaps(entities, settings)
    proposals = build_proposals(gaps, settings, "corr-123")
    keys = [(p.target, p.runbook_id) for p in proposals]
    assert len(keys) == len(set(keys))


def test_no_runbook_for_metrics_probe_or_orphan(
    settings: Settings, entities: List[ObservabilityEntity]
) -> None:
    gaps = detect_gaps(entities, settings)
    proposals = build_proposals(gaps, settings, "corr-123")
    # orphan-svc is missing metrics but there is no metrics remediation runbook
    orphan_runbooks = {p.runbook_id for p in proposals if p.target == "orphan-svc"}
    assert "RB-OBS-BACKFILL-LOGS-001" in orphan_runbooks
    assert all("METRIC" not in rb.upper() for rb in orphan_runbooks)


# --------------------------------------------------------------------------- #
# Engine + report aggregation
# --------------------------------------------------------------------------- #
def test_engine_report_aggregates(
    settings: Settings, signer: LickSigner, entities: List[ObservabilityEntity]
) -> None:
    engine = ObsEngine(settings, signer)
    report = engine.analyze(ObservabilityInventory(entities=entities), "corr-abc")

    assert report.entity_count == 4
    assert report.all_entities_covered is False
    assert report.failing_count == 2
    assert report.correlation_id == "corr-abc"
    assert report.lick_signature is not None


def test_engine_all_covered_when_healthy(settings: Settings, signer: LickSigner) -> None:
    engine = ObsEngine(settings, signer)
    healthy = ObservabilityEntity(
        entity_name="all-good",
        tier="tier1",
        has_traces=True,
        has_metrics=True,
        has_logs=True,
        has_health_probe=True,
        has_dashboard=True,
        has_alert_rule=True,
        slo_linked=True,
    )
    report = engine.analyze(ObservabilityInventory(entities=[healthy]), "c1")
    assert report.all_entities_covered is True
    assert report.failing_count == 0


# --------------------------------------------------------------------------- #
# Security: LICK signer
# --------------------------------------------------------------------------- #
def test_lick_signature_verifies(signer: LickSigner) -> None:
    payload = {"a": 1, "b": "two"}
    sig = signer.sign(payload)
    assert signer.verify(payload, sig) is True
    assert sig.to_dict()["algorithm"] == "HMAC-SHA256"


def test_lick_signature_rejects_tampered_payload(signer: LickSigner) -> None:
    sig = signer.sign({"a": 1})
    assert signer.verify({"a": 2}, sig) is False


def test_lick_disabled_raises() -> None:
    disabled = Settings(lick_allow_dev_key=False)
    signer = LickSigner(disabled)
    assert signer.enabled is False
    with pytest.raises(SecurityError) as excinfo:
        signer.sign({"a": 1})
    assert excinfo.value.code == "LICK_KEY_NOT_PROVISIONED"
    assert excinfo.value.http_status == 503


# --------------------------------------------------------------------------- #
# Security: JWT verifier
# --------------------------------------------------------------------------- #
def test_jwt_not_enforced_returns_anonymous() -> None:
    verifier = JwtVerifier(Settings(auth_enforce=False))
    claims = verifier.verify(None)
    assert claims.get("_verified") is False


def test_jwt_enforced_missing_token_raises() -> None:
    verifier = JwtVerifier(Settings(auth_enforce=True))
    assert verifier.enforced is True
    with pytest.raises(SecurityError) as excinfo:
        verifier.verify(None)
    assert excinfo.value.code == "JWT_MISSING"
    assert excinfo.value.http_status == 401


def test_jwt_enforced_without_key_raises() -> None:
    verifier = JwtVerifier(Settings(auth_enforce=True))
    with pytest.raises(SecurityError) as excinfo:
        verifier.verify("some.token.value")
    assert excinfo.value.code == "JWT_KEY_NOT_PROVISIONED"
    assert excinfo.value.http_status == 503


# --------------------------------------------------------------------------- #
# Security: upstream client fail-closed
# --------------------------------------------------------------------------- #
def test_upstream_not_configured_raises() -> None:
    client = UpstreamClient(Settings())
    assert client.configured is False
    with pytest.raises(UpstreamError) as excinfo:
        asyncio.run(client.snapshot("corr-1"))
    assert excinfo.value.code == "UPSTREAM_NOT_CONFIGURED"
    assert excinfo.value.http_status == 503


def test_parse_inventory_accepts_list_and_dict() -> None:
    from_list = UpstreamClient.parse_inventory(
        [{"entityName": "svc-a", "hasTraces": True}]
    )
    assert len(from_list.entities) == 1
    assert from_list.entities[0].entity_name == "svc-a"

    from_dict = UpstreamClient.parse_inventory(
        {"source": "test", "entities": [{"entityName": "svc-b"}]}
    )
    assert from_dict.source == "test"
    assert from_dict.entities[0].entity_name == "svc-b"


def test_parse_inventory_rejects_bad_shape() -> None:
    with pytest.raises(UpstreamError) as excinfo:
        UpstreamClient.parse_inventory("not-a-payload")
    assert excinfo.value.code == "UPSTREAM_HTTP_ERROR"
