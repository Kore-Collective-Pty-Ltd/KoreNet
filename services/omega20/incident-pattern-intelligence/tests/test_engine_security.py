"""Engine, clustering, pattern, runbook and security tests.

Every assertion is grounded in the deterministic fixture history built in conftest.py.
The tests exercise exact-decimal MTTR clustering, prevention-pattern detection with
severity ranking, propose-only runbook shaping, engine aggregation + LICK signing, JWT
verification fail-closed behaviour, and upstream parsing.
"""

from __future__ import annotations

from decimal import Decimal
from typing import List

import pytest
from ipi.clustering import build_clusters, mttr_minutes
from ipi.config import Settings
from ipi.engine import IpiEngine
from ipi.models import (
    ClusterStatus,
    Incident,
    IncidentHistory,
    PatternType,
    Severity,
    TrendDirection,
)
from ipi.patterns import detect_patterns
from ipi.runbooks import build_proposals
from ipi.security import (
    JwtVerifier,
    LickSignature,
    LickSigner,
    SecurityError,
    new_correlation_id,
)
from ipi.upstream import UpstreamClient, UpstreamError


def _by_key(clusters):
    return {cluster.cluster_key: cluster for cluster in clusters}


# --------------------------------------------------------------------------- #
# Clustering + exact MTTR arithmetic
# --------------------------------------------------------------------------- #
def test_cluster_count_and_ordering(incidents: List[Incident], settings: Settings):
    clusters = build_clusters(incidents, settings)
    assert len(clusters) == 5
    ordered_keys = [cluster.cluster_key for cluster in clusters]
    assert ordered_keys == [
        "ledger::sync-lag",
        "payments::gateway-timeout",
        "auth::token-expiry",
        "search::index-corruption",
        "cache::eviction-storm",
    ]


def test_payments_cluster_exact_metrics(incidents: List[Incident], settings: Settings):
    cluster = _by_key(build_clusters(incidents, settings))["payments::gateway-timeout"]
    assert cluster.occurrence_count == 3
    assert cluster.resolved_count == 3
    assert cluster.open_count == 0
    assert cluster.mean_mttr_minutes == Decimal("146.6667")
    assert cluster.median_mttr_minutes == Decimal("180.0000")
    assert cluster.mttr_driver_score == Decimal("440.0001")
    assert cluster.recurrence_rate == Decimal("0.6667")
    assert cluster.trend is TrendDirection.WORSENING
    assert cluster.has_runbook is False
    assert cluster.status is ClusterStatus.FAILING
    assert cluster.severity_breakdown["HIGH"] == 3


def test_open_incident_cluster_is_healthy(
    incidents: List[Incident], settings: Settings
):
    cluster = _by_key(build_clusters(incidents, settings))["cache::eviction-storm"]
    assert cluster.occurrence_count == 1
    assert cluster.open_count == 1
    assert cluster.resolved_count == 0
    assert cluster.mean_mttr_minutes == Decimal("0.0000")
    assert cluster.mttr_driver_score == Decimal("0.0000")
    assert cluster.recurrence_rate == Decimal("0.0000")
    assert cluster.trend is TrendDirection.STABLE
    assert cluster.status is ClusterStatus.HEALTHY


def test_ledger_cluster_regression_degraded(
    incidents: List[Incident], settings: Settings
):
    cluster = _by_key(build_clusters(incidents, settings))["ledger::sync-lag"]
    assert cluster.mean_mttr_minutes == Decimal("300.0000")
    assert cluster.mttr_driver_score == Decimal("600.0000")
    assert cluster.status is ClusterStatus.DEGRADED


def test_mttr_minutes_none_for_open_incident(settings: Settings):
    incident = Incident(
        id="open",
        service="svc",
        category="cat",
        startedAt="2026-01-10T00:00:00+00:00",
        resolvedAt=None,
    )
    assert mttr_minutes(incident) is None


def test_mttr_minutes_exact_decimal():
    incident = Incident(
        id="x",
        service="svc",
        category="cat",
        startedAt="2026-01-10T00:00:00+00:00",
        resolvedAt="2026-01-10T00:01:30+00:00",
    )
    assert mttr_minutes(incident) == Decimal("1.5000")


# --------------------------------------------------------------------------- #
# Pattern detection + severity ranking
# --------------------------------------------------------------------------- #
def test_pattern_count_and_critical_first(
    incidents: List[Incident], settings: Settings
):
    clusters = build_clusters(incidents, settings)
    patterns = detect_patterns(clusters, incidents, settings)
    assert len(patterns) == 7
    # Both leading patterns are CRITICAL (regression + no-runbook).
    assert patterns[0].severity is Severity.CRITICAL
    assert patterns[1].severity is Severity.CRITICAL
    assert patterns[0].pattern_type is PatternType.MTTR_REGRESSION
    assert patterns[0].target == "ledger::sync-lag"
    assert patterns[1].pattern_type is PatternType.NO_RUNBOOK
    assert patterns[1].target == "payments::gateway-timeout"


def test_no_single_point_of_failure(incidents: List[Incident], settings: Settings):
    clusters = build_clusters(incidents, settings)
    patterns = detect_patterns(clusters, incidents, settings)
    assert not any(
        pattern.pattern_type is PatternType.SINGLE_POINT_FAILURE for pattern in patterns
    )


def test_alert_noise_detected_for_low_severity_cluster(
    incidents: List[Incident], settings: Settings
):
    clusters = build_clusters(incidents, settings)
    patterns = detect_patterns(clusters, incidents, settings)
    noise = [
        pattern
        for pattern in patterns
        if pattern.pattern_type is PatternType.ALERT_NOISE
    ]
    assert len(noise) == 1
    assert noise[0].target == "search::index-corruption"
    assert noise[0].severity is Severity.MEDIUM


def test_spof_detected_when_one_service_dominates(settings: Settings):
    incidents = [
        Incident(
            id=f"s{i}",
            service="payments",
            category=f"cat-{i}",
            startedAt="2026-01-10T00:00:00+00:00",
            resolvedAt="2026-01-10T00:05:00+00:00",
        )
        for i in range(3)
    ]
    clusters = build_clusters(incidents, settings)
    patterns = detect_patterns(clusters, incidents, settings)
    spof = [
        pattern
        for pattern in patterns
        if pattern.pattern_type is PatternType.SINGLE_POINT_FAILURE
    ]
    assert len(spof) == 1
    assert spof[0].target == "payments"
    assert spof[0].severity is Severity.CRITICAL


# --------------------------------------------------------------------------- #
# Propose-only runbook shaping
# --------------------------------------------------------------------------- #
def test_proposals_are_propose_only_and_deduplicated(
    incidents: List[Incident], settings: Settings
):
    clusters = build_clusters(incidents, settings)
    patterns = detect_patterns(clusters, incidents, settings)
    correlation_id = "11111111-1111-4111-8111-111111111111"
    proposals = build_proposals(patterns, settings, correlation_id)

    assert len(proposals) == 7
    for proposal in proposals:
        assert proposal.execution_tool == "runbooks_execute"
        assert proposal.correlation_id == correlation_id
        assert proposal.confirmation_phrase == (
            f"CONFIRM RUNBOOK EXECUTION: {proposal.runbook_id}"
        )
        assert proposal.runbook_id.startswith("RB-IPI-")

    by_target = {}
    for proposal in proposals:
        by_target.setdefault(proposal.target, set()).add(proposal.runbook_id)

    assert by_target["payments::gateway-timeout"] == {
        "RB-IPI-ADD-AUTOMATION-001",
        "RB-IPI-ADD-RUNBOOK-001",
        "RB-IPI-ESCALATE-CHRONIC-001",
    }
    assert by_target["search::index-corruption"] == {
        "RB-IPI-ADD-AUTOMATION-001",
        "RB-IPI-TUNE-ALERT-001",
    }
    assert by_target["ledger::sync-lag"] == {"RB-IPI-ESCALATE-CHRONIC-001"}
    assert by_target["auth::token-expiry"] == {"RB-IPI-ADD-RUNBOOK-001"}
    assert "cache::eviction-storm" not in by_target


def test_proposals_capped_per_class(incidents: List[Incident]):
    settings = Settings(lick_allow_dev_key=True, max_proposals_per_class=1)
    clusters = build_clusters(incidents, settings)
    patterns = detect_patterns(clusters, incidents, settings)
    proposals = build_proposals(patterns, settings, new_correlation_id())
    counts = {}
    for proposal in proposals:
        counts[proposal.runbook_id] = counts.get(proposal.runbook_id, 0) + 1
    assert all(count <= 1 for count in counts.values())


# --------------------------------------------------------------------------- #
# Engine aggregation + LICK signing
# --------------------------------------------------------------------------- #
def test_engine_aggregate_report(history: IncidentHistory, settings: Settings):
    engine = IpiEngine(settings, LickSigner(settings))
    correlation_id = "22222222-2222-4222-8222-222222222222"
    report = engine.analyze(history, correlation_id)

    assert report.correlation_id == correlation_id
    assert report.incident_count == 13
    assert report.cluster_count == 5
    assert report.chronic_count == 2
    assert report.failing_count == 2
    assert report.all_clusters_healthy is False
    assert len(report.patterns) == 7
    assert len(report.proposals) == 7


def test_engine_signs_report_and_verifies(history: IncidentHistory, settings: Settings):
    signer = LickSigner(settings)
    engine = IpiEngine(settings, signer)
    report = engine.analyze(history, new_correlation_id())

    assert report.lick_signature is not None
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"
    assert report.lick_signature["keyId"] == "ipi-lick-dev"

    signable = report.model_dump(mode="json", by_alias=True, exclude={"lick_signature"})
    restored = LickSignature(
        signature=report.lick_signature["signature"],
        timestamp=report.lick_signature["timestamp"],
        nonce=report.lick_signature["nonce"],
        key_id=report.lick_signature["keyId"],
    )
    assert signer.verify(signable, restored) is True


def test_engine_clusters_helper(history: IncidentHistory, settings: Settings):
    engine = IpiEngine(settings, LickSigner(settings))
    clusters = engine.clusters(history)
    assert len(clusters) == 5


# --------------------------------------------------------------------------- #
# LICK signer fail-closed
# --------------------------------------------------------------------------- #
def test_lick_signer_dev_key_id(settings: Settings):
    signer = LickSigner(settings)
    assert signer.enabled is True
    assert signer.key_id == "ipi-lick-dev"


def test_lick_signer_tamper_rejected(settings: Settings):
    signer = LickSigner(settings)
    signature = signer.sign({"a": 1})
    tampered = LickSignature(
        signature=signature.signature,
        timestamp=signature.timestamp,
        nonce=signature.nonce,
        key_id=signature.key_id,
    )
    assert signer.verify({"a": 2}, tampered) is False


def test_lick_signer_disabled_fails_closed():
    signer = LickSigner(Settings(lick_allow_dev_key=False))
    assert signer.enabled is False
    with pytest.raises(SecurityError) as excinfo:
        signer.sign({"a": 1})
    assert excinfo.value.code == "LICK_KEY_NOT_PROVISIONED"
    assert excinfo.value.http_status == 503


# --------------------------------------------------------------------------- #
# JWT verifier fail-closed
# --------------------------------------------------------------------------- #
def test_jwt_not_enforced_returns_anonymous():
    verifier = JwtVerifier(Settings(auth_enforce=False))
    claims = verifier.verify(None)
    assert claims["sub"] == "anonymous"
    assert claims["_verified"] is False


def test_jwt_enforced_missing_token():
    verifier = JwtVerifier(Settings(auth_enforce=True))
    with pytest.raises(SecurityError) as excinfo:
        verifier.verify(None)
    assert excinfo.value.code == "JWT_MISSING"
    assert excinfo.value.http_status == 401


def test_jwt_enforced_without_key():
    verifier = JwtVerifier(Settings(auth_enforce=True))
    with pytest.raises(SecurityError) as excinfo:
        verifier.verify("some.bearer.token")
    assert excinfo.value.code == "JWT_KEY_NOT_PROVISIONED"
    assert excinfo.value.http_status == 503


# --------------------------------------------------------------------------- #
# Upstream parsing + configuration
# --------------------------------------------------------------------------- #
def test_upstream_not_configured_fails_closed():
    client = UpstreamClient(Settings())
    assert client.configured is False
    with pytest.raises(UpstreamError) as excinfo:
        client.snapshot(new_correlation_id())
    assert excinfo.value.code == "UPSTREAM_NOT_CONFIGURED"
    assert excinfo.value.http_status == 503


def test_upstream_parse_list_payload():
    history = UpstreamClient.parse_history(
        [
            {
                "id": "i1",
                "service": "svc",
                "category": "cat",
                "startedAt": "2026-01-10T00:00:00+00:00",
                "resolvedAt": "2026-01-10T00:10:00+00:00",
            }
        ]
    )
    assert isinstance(history, IncidentHistory)
    assert len(history.incidents) == 1
    assert history.incidents[0].incident_id == "i1"


def test_upstream_parse_dict_payload():
    history = UpstreamClient.parse_history(
        {
            "capturedAt": "2026-01-10T00:00:00+00:00",
            "source": "upstream",
            "incidents": [
                {
                    "id": "i2",
                    "service": "svc",
                    "category": "cat",
                    "startedAt": "2026-01-10T00:00:00+00:00",
                }
            ],
        }
    )
    assert history.source == "upstream"
    assert len(history.incidents) == 1


def test_upstream_parse_bad_shape():
    with pytest.raises(UpstreamError) as excinfo:
        UpstreamClient.parse_history(42)
    assert excinfo.value.code == "UPSTREAM_HTTP_ERROR"
