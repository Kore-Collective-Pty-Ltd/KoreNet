"""Tests for root-cause correlation and remediation planning."""

from __future__ import annotations

from shi.anomaly import AnomalyDetector
from shi.config import get_settings
from shi.health_scoring import HealthScorer
from shi.models import RiskTier, RootCauseCategory
from shi.rca import RootCauseAnalyzer
from shi.remediation import APPROVED_RUNBOOKS, RemediationPlanner


def _pipeline(snapshot):
    settings = get_settings()
    scorer = HealthScorer(settings)
    health = [scorer.score(s) for s in snapshot.services]
    anomalies = AnomalyDetector(settings).detect_all(snapshot.metrics)

    # Build event-flow findings the way the engine does.
    from shi.engine import SelfHealingEngine
    from shi.events import EventPublisher
    from shi.persistence import Repository
    from shi.security import LickSigner
    from shi.upstream import UpstreamClient

    events = EventPublisher(settings)
    engine = SelfHealingEngine(
        settings,
        events,
        UpstreamClient(settings, events),
        Repository(settings, events),
        LickSigner(settings),
    )
    event_flows = engine._event_flow_findings(snapshot.event_flows)
    findings = RootCauseAnalyzer().analyze(snapshot, health, anomalies, event_flows)
    return health, findings


def test_root_cause_categories(snapshot):
    _, findings = _pipeline(snapshot)
    categories = {f.category for f in findings}
    assert RootCauseCategory.CRASH_LOOP in categories
    assert RootCauseCategory.FAILED_ROLLOUT in categories
    assert RootCauseCategory.RESOURCE_SATURATION in categories
    assert RootCauseCategory.DEPENDENCY_CASCADE in categories
    assert RootCauseCategory.NODE_PRESSURE in categories
    assert RootCauseCategory.EVENT_SILENCE in categories
    assert RootCauseCategory.LATENCY_REGRESSION in categories


def test_dependency_cascade_root(snapshot):
    _, findings = _pipeline(snapshot)
    cascade = [
        f for f in findings if f.category == RootCauseCategory.DEPENDENCY_CASCADE
    ]
    assert cascade
    # ledger-db is the unhealthy dependency root of payment-api.
    assert "ledger-db" in cascade[0].affected_services
    assert "payment-api" in cascade[0].affected_services


def test_remediations_are_gated_and_approved(snapshot):
    health, findings = _pipeline(snapshot)
    proposals = RemediationPlanner().plan("corr-x", findings, health)
    assert proposals
    for p in proposals:
        assert p.runbook_id in APPROVED_RUNBOOKS
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"
        assert p.execution_tool == "runbooks_execute"
    # A failed rollout must yield a rollback proposal.
    assert any(p.runbook_id == "RB-DEPLOY-ROLLBACK-001" for p in proposals)
    # Node pressure must yield a TIER2 cordon proposal.
    assert any(
        p.runbook_id == "RB-NODE-CORDON-001" and p.risk_tier == RiskTier.TIER2
        for p in proposals
    )
    # Saturation/latency must yield a scale proposal.
    assert any(p.runbook_id == "RB-DEPLOY-SCALE-001" for p in proposals)


def test_remediation_ordering_tier1_first(snapshot):
    health, findings = _pipeline(snapshot)
    proposals = RemediationPlanner().plan("corr-y", findings, health)
    tiers = [p.risk_tier.value for p in proposals]
    assert tiers == sorted(tiers)  # TIER1 before TIER2
