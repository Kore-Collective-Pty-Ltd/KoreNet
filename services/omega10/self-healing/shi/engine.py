"""Engine orchestration — produces a signed, persisted HealthReport.

Flow:
  platform snapshot -> per-service health scoring -> anomaly detection
  -> event-flow analysis -> root-cause correlation -> remediation proposals
  -> LICK signature -> persist -> emit event.
"""

from __future__ import annotations

from typing import List

from .anomaly import AnomalyDetector
from .config import Settings
from .events import EventPublisher
from .health_scoring import HealthScorer
from .models import (
    EventFlowFinding,
    EventFlowSignal,
    HealthReport,
    HealthState,
    PlatformSnapshot,
    ServiceHealth,
)
from .persistence import Repository
from .rca import RootCauseAnalyzer
from .remediation import RemediationPlanner
from .security import LickSigner, SecurityError
from .upstream import UpstreamClient


def _overall_state(score: float, settings: Settings) -> HealthState:
    if score >= settings.degraded_threshold:
        return HealthState.HEALTHY
    if score >= settings.unhealthy_threshold:
        return HealthState.DEGRADED
    if score >= 0.3:
        return HealthState.UNHEALTHY
    return HealthState.CRITICAL


class SelfHealingEngine:
    def __init__(
        self,
        settings: Settings,
        events: EventPublisher,
        upstream: UpstreamClient,
        repository: Repository,
        signer: LickSigner,
    ) -> None:
        self._settings = settings
        self._events = events
        self._upstream = upstream
        self._repo = repository
        self._signer = signer
        self._scorer = HealthScorer(settings)
        self._anomaly = AnomalyDetector(settings)
        self._rca = RootCauseAnalyzer()
        self._planner = RemediationPlanner()

    def _event_flow_findings(
        self, flows: List[EventFlowSignal]
    ) -> List[EventFlowFinding]:
        findings: List[EventFlowFinding] = []
        for ef in flows:
            silent = ef.last_message_age_seconds > max(
                self._settings.event_staleness_seconds, ef.expected_interval_seconds * 3
            )
            if silent or ef.dead_letter_count > 0:
                detail = []
                if silent:
                    detail.append(
                        f"no message for {ef.last_message_age_seconds}s "
                        f"(expected every ~{ef.expected_interval_seconds}s)"
                    )
                if ef.dead_letter_count > 0:
                    detail.append(f"{ef.dead_letter_count} dead-lettered")
                findings.append(
                    EventFlowFinding(
                        topic=ef.topic,
                        silent=silent,
                        lastMessageAgeSeconds=ef.last_message_age_seconds,
                        deadLetterCount=ef.dead_letter_count,
                        detail="; ".join(detail),
                    )
                )
        return findings

    async def analyze_now(
        self, correlation_id: str, persist: bool = True
    ) -> HealthReport:
        snapshot = await self._upstream.snapshot(correlation_id)
        return await self.analyze_snapshot(snapshot, correlation_id, persist=persist)

    async def analyze_snapshot(
        self, snapshot: PlatformSnapshot, correlation_id: str, persist: bool = True
    ) -> HealthReport:
        service_health: List[ServiceHealth] = [
            self._scorer.score(sig) for sig in snapshot.services
        ]
        anomalies = self._anomaly.detect_all(snapshot.metrics)
        event_flows = self._event_flow_findings(snapshot.event_flows)
        findings = self._rca.analyze(snapshot, service_health, anomalies, event_flows)
        remediations = self._planner.plan(correlation_id, findings, service_health)

        overall_score = (
            round(sum(h.score for h in service_health) / len(service_health), 4)
            if service_health
            else 1.0
        )
        overall_state = _overall_state(overall_score, self._settings)

        report = HealthReport(
            correlationId=correlation_id,
            overallScore=overall_score,
            overallState=overall_state,
            services=service_health,
            anomalies=anomalies,
            eventFlows=event_flows,
            rootCauses=findings,
            remediations=remediations,
        )

        # LICK signature over the authoritative payload.
        signable = report.model_dump(
            by_alias=True, exclude={"lick_signature", "generated_at"}
        )
        try:
            report.lick_signature = self._signer.sign(signable).to_dict()
        except SecurityError:
            if self._settings.lick_key or self._settings.lick_allow_dev_key:
                raise
            report.lick_signature = {
                "algorithm": "HMAC-SHA256",
                "signature": "",
                "keyId": "unprovisioned",
                "warning": "LICK key not provisioned; output is UNSIGNED",
            }

        severity = "LOW"
        if overall_state == HealthState.CRITICAL:
            severity = "CRITICAL"
        elif overall_state == HealthState.UNHEALTHY:
            severity = "HIGH"
        elif overall_state == HealthState.DEGRADED:
            severity = "MEDIUM"

        self._events.emit(
            "shi.health.report.generated",
            correlation_id,
            {
                "overallScore": overall_score,
                "overallState": overall_state.value,
                "servicesScored": len(service_health),
                "unhealthy": sum(
                    1
                    for h in service_health
                    if h.state in (HealthState.UNHEALTHY, HealthState.CRITICAL)
                ),
                "rootCauses": [f.category.value for f in findings],
                "remediations": [r.runbook_id for r in remediations],
                "signed": bool(self._signer.enabled),
            },
            severity=severity,
        )

        if persist:
            await self._repo.save_report(report)
        return report
