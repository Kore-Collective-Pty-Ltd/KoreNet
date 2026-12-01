"""Incident analysis orchestrator for the Autonomous Incident Commander.

Deterministic and stateless (thread-safe): given a batch of fleet signals it
correlates them into deduplicated incidents, computes severity, assigns a
recommended commander role, drafts operator comms, builds an escalation plan,
and PROPOSES gated remediation runbooks (never executes them). Resolved
incidents also yield a post-incident review. Every authoritative output is
LICK-signed over its by-alias JSON with the signature field excluded so a
verifier can reconstruct the exact signed payload. All monetary values are
exact ``decimal.Decimal``.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from .config import Settings
from .correlation import SignalCorrelator
from .models import (
    Category,
    Comms,
    EscalationTarget,
    Incident,
    IncidentEvent,
    IncidentReport,
    IncidentSignal,
    IncidentState,
    PostIncidentReview,
    RawSeverity,
    SevLevel,
    SignalBatch,
)
from .runbooks import propose_incident_runbooks
from .security import LickSigner, new_correlation_id

_RAW_WEIGHT = {
    RawSeverity.LOW: 1,
    RawSeverity.MEDIUM: 2,
    RawSeverity.HIGH: 3,
    RawSeverity.CRITICAL: 4,
}

# Financial / value-bearing domains — a HIGH signal here with value at risk is
# treated as SEV1 (customer/settlement-impacting).
_FINANCIAL = {Category.PAYMENT, Category.SETTLEMENT, Category.VAULT}

_COMMANDER_ROLE = {
    Category.PAYMENT: "Payments Incident Commander",
    Category.SETTLEMENT: "Settlement Incident Commander",
    Category.COMPLIANCE: "Compliance Incident Commander",
    Category.INFRASTRUCTURE: "Platform Incident Commander",
    Category.VAULT: "Security & Vault Incident Commander",
    Category.SECURITY: "Security Incident Commander",
    Category.UNKNOWN: "Duty Incident Commander",
}

_SEV_RANK = {
    SevLevel.SEV1: 0,
    SevLevel.SEV2: 1,
    SevLevel.SEV3: 2,
    SevLevel.SEV4: 3,
}

_OPEN_STATES = {
    IncidentState.DETECTED,
    IncidentState.TRIAGED,
    IncidentState.MITIGATING,
    IncidentState.MONITORING,
}


class IncidentEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer
        self._correlator = SignalCorrelator(settings)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def analyze(
        self, batch: SignalBatch, correlation_id: Optional[str] = None
    ) -> IncidentReport:
        """Correlate a signal batch into a signed incident report."""
        correlation_id = correlation_id or new_correlation_id()
        clusters = self._correlator.correlate(list(batch.signals))

        incidents: List[Incident] = []
        for cluster in clusters:
            if len(cluster) < self._settings.min_signals_for_incident:
                continue
            incidents.append(self._build_incident(cluster, correlation_id))

        incidents.sort(
            key=lambda inc: (
                _SEV_RANK[inc.severity],
                -inc.value_at_risk,
                inc.incident_id,
            )
        )

        open_count = sum(1 for inc in incidents if inc.state in _OPEN_STATES)
        sev1_count = sum(1 for inc in incidents if inc.severity is SevLevel.SEV1)
        total_var = sum((inc.value_at_risk for inc in incidents), Decimal("0"))
        reviews = [
            self._review(inc)
            for inc in incidents
            if inc.state is IncidentState.RESOLVED
        ]

        report = IncidentReport(
            correlation_id=correlation_id,
            generated_at=datetime.now(timezone.utc),
            incidents=incidents,
            open_count=open_count,
            sev1_count=sev1_count,
            total_value_at_risk=total_var,
            reviews=reviews,
        )
        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report

    # ------------------------------------------------------------------
    # Incident construction
    # ------------------------------------------------------------------
    def _build_incident(
        self, cluster: List[IncidentSignal], correlation_id: str
    ) -> Incident:
        ordered = sorted(cluster, key=lambda s: (s.timestamp, s.signal_id))
        signal_ids = sorted({s.signal_id for s in cluster})
        services = sorted({s.service for s in cluster if s.service})
        correlation_ids = sorted(
            {s.correlation_id for s in cluster if s.correlation_id}
        )

        category = self._dominant_category(cluster)
        max_raw = max((s.severity for s in cluster), key=lambda r: _RAW_WEIGHT[r])
        value_at_risk = sum((s.value_at_risk for s in cluster), Decimal("0"))
        severity = self._severity(max_raw, category, value_at_risk)
        state = self._state(ordered)
        commander_role = _COMMANDER_ROLE[category]

        incident_id = (
            "INC-"
            + hashlib.sha256("|".join(signal_ids).encode("utf-8"))
            .hexdigest()[:12]
            .upper()
        )

        opened_at = ordered[0].timestamp
        updated_at = ordered[-1].timestamp

        proposals = propose_incident_runbooks(
            incident_id=incident_id,
            severity=severity,
            category=category,
            commander_role=commander_role,
            correlation_ids=correlation_ids,
            value_at_risk=value_at_risk,
            state=state,
            correlation_id=correlation_id,
        )
        escalations = self._escalations(severity, category, commander_role)
        comms = self._comms(
            incident_id,
            severity,
            category,
            state,
            services,
            len(cluster),
            value_at_risk,
            commander_role,
            proposals,
            escalations,
        )
        root_cause = self._root_cause(ordered, category, services)
        timeline = self._timeline(
            ordered, severity, state, updated_at, proposals, escalations, comms
        )

        return Incident(
            incident_id=incident_id,
            title=self._title(severity, category, services),
            state=state,
            severity=severity,
            category=category,
            affected_services=services,
            commander_role=commander_role,
            opened_at=opened_at,
            updated_at=updated_at,
            correlation_ids=correlation_ids,
            signal_ids=signal_ids,
            signal_count=len(cluster),
            value_at_risk=value_at_risk,
            timeline=timeline,
            proposed_runbooks=proposals,
            escalations=escalations,
            comms=comms,
            root_cause_summary=root_cause,
        )

    # ------------------------------------------------------------------
    # Analyzers (deterministic)
    # ------------------------------------------------------------------
    @staticmethod
    def _dominant_category(cluster: List[IncidentSignal]) -> Category:
        counts = Counter(
            s.category for s in cluster if s.category is not Category.UNKNOWN
        )
        if not counts:
            return Category.UNKNOWN
        top = max(counts.values())
        # Deterministic tie-break by enum declaration order.
        for cat in Category:
            if counts.get(cat, 0) == top:
                return cat
        return Category.UNKNOWN

    @staticmethod
    def _severity(
        max_raw: RawSeverity, category: Category, value_at_risk: Decimal
    ) -> SevLevel:
        if max_raw is RawSeverity.CRITICAL:
            return SevLevel.SEV1
        if max_raw is RawSeverity.HIGH:
            if category in _FINANCIAL and value_at_risk > Decimal("0"):
                return SevLevel.SEV1
            return SevLevel.SEV2
        if max_raw is RawSeverity.MEDIUM:
            return SevLevel.SEV3
        return SevLevel.SEV4

    @staticmethod
    def _state(ordered: List[IncidentSignal]) -> IncidentState:
        # The most recent signal drives current state: an explicit recovery
        # signal (data.resolved == True) closes the incident to RESOLVED.
        latest = ordered[-1]
        if latest.data.get("resolved") is True:
            return IncidentState.RESOLVED
        return IncidentState.DETECTED

    @staticmethod
    def _title(severity: SevLevel, category: Category, services: List[str]) -> str:
        svc = ", ".join(services) if services else "unspecified services"
        return f"{severity.value} {category.value} — {svc}"

    def _escalations(
        self, severity: SevLevel, category: Category, commander_role: str
    ) -> List[EscalationTarget]:
        bridge = (
            "KoreNet Incident Bridge"
            if severity in {SevLevel.SEV1, SevLevel.SEV2}
            else "KoreNet Platform"
        )
        targets: List[EscalationTarget] = [
            EscalationTarget(
                role=commander_role,
                channel=bridge,
                reason=(
                    f"Own and drive the {severity.value} {category.value} incident."
                ),
                severity=severity,
            )
        ]
        if severity is SevLevel.SEV1:
            targets.append(
                EscalationTarget(
                    role="Executive On-Call",
                    channel="KoreNet Executive On-Call",
                    reason=(
                        "SEV1 requires executive awareness and all-hands "
                        "mobilisation."
                    ),
                    severity=severity,
                )
            )
            if category in _FINANCIAL:
                targets.append(
                    EscalationTarget(
                        role="Treasury Duty Manager",
                        channel="KoreNet Treasury",
                        reason="Financial-domain SEV1 with value at risk.",
                        severity=severity,
                    )
                )
        if category is Category.COMPLIANCE:
            targets.append(
                EscalationTarget(
                    role="Compliance Duty Officer",
                    channel="KoreNet Compliance & Operations",
                    reason="Compliance-domain incident requires compliance oversight.",
                    severity=severity,
                )
            )
        if category in {Category.VAULT, Category.SECURITY}:
            targets.append(
                EscalationTarget(
                    role="Security Duty Officer",
                    channel="KoreNet Security",
                    reason="Security/vault incident requires the security response team.",
                    severity=severity,
                )
            )
        return targets

    @staticmethod
    def _comms(
        incident_id: str,
        severity: SevLevel,
        category: Category,
        state: IncidentState,
        services: List[str],
        signal_count: int,
        value_at_risk: Decimal,
        commander_role: str,
        proposals: List[dict],
        escalations: List[EscalationTarget],
    ) -> Comms:
        svc = ", ".join(services) if services else "unspecified services"
        runbook_ids = ", ".join(p["runbookId"] for p in proposals) or "none"
        sitrep_lines = [
            f"INCIDENT {incident_id} — {severity.value} {category.value}",
            f"State: {state.value}",
            f"Affected services: {svc}",
            f"Correlated signals: {signal_count}",
            f"Value at risk: {value_at_risk}",
            f"Commander: {commander_role}",
            f"Proposed (propose-only, gated): {runbook_ids}",
            (
                "AIC performs NO execution — every proposal requires the human "
                "confirmation phrase via the runbook-executor (PNR preflight)."
            ),
        ]
        status_line = (
            f"{severity.value} {category.value} incident {incident_id}: "
            f"{signal_count} signal(s) across {len(services) or 1} service(s); "
            f"commander {commander_role}; state {state.value}."
        )
        stakeholders = sorted({commander_role} | {e.role for e in escalations})
        return Comms(
            sitrep="\n".join(sitrep_lines),
            status_line=status_line,
            stakeholders=stakeholders,
        )

    @staticmethod
    def _root_cause(
        ordered: List[IncidentSignal], category: Category, services: List[str]
    ) -> str:
        first = ordered[0]
        svc = ", ".join(services) if services else "unspecified services"
        trigger = first.message or first.category.value
        return (
            f"Correlated {category.value} signals on {svc}; earliest indicator "
            f"from {first.source} ({first.severity.value}): {trigger}. Root cause "
            "to be confirmed during triage — this is an automated correlation, "
            "not a verified determination."
        )

    def _timeline(
        self,
        ordered: List[IncidentSignal],
        severity: SevLevel,
        state: IncidentState,
        updated_at: datetime,
        proposals: List[dict],
        escalations: List[EscalationTarget],
        comms: Comms,
    ) -> List[IncidentEvent]:
        source = self._settings.service_name
        timeline: List[IncidentEvent] = []
        for signal in ordered:
            detail = (
                f"[{signal.severity.value}] {signal.source}: "
                f"{signal.message or signal.category.value}"
            )
            timeline.append(
                IncidentEvent(
                    ts=signal.timestamp,
                    kind="SIGNAL",
                    detail=detail,
                    source=signal.service or signal.source,
                )
            )
        timeline.append(
            IncidentEvent(
                ts=updated_at,
                kind="STATE_CHANGE",
                detail=f"Incident classified {severity.value}; state {state.value}.",
                source=source,
            )
        )
        for proposal in proposals:
            timeline.append(
                IncidentEvent(
                    ts=updated_at,
                    kind="PROPOSAL",
                    detail=f"Propose {proposal['runbookId']} (gated, not executed).",
                    source=source,
                )
            )
        for target in escalations:
            timeline.append(
                IncidentEvent(
                    ts=updated_at,
                    kind="ESCALATION",
                    detail=f"Escalate to {target.role} via {target.channel}.",
                    source=source,
                )
            )
        timeline.append(
            IncidentEvent(
                ts=updated_at,
                kind="COMMS",
                detail=comms.status_line,
                source=source,
            )
        )
        return timeline

    # ------------------------------------------------------------------
    # Post-incident review (for RESOLVED incidents)
    # ------------------------------------------------------------------
    def _review(self, incident: Incident) -> PostIncidentReview:
        elapsed = (incident.updated_at - incident.opened_at).total_seconds()
        svc = (
            ", ".join(incident.affected_services)
            if incident.affected_services
            else "unspecified services"
        )
        summary = (
            f"{incident.severity.value} {incident.category.value} incident on "
            f"{svc} resolved after {incident.signal_count} correlated signal(s) "
            f"over {elapsed:.0f}s."
        )
        contributing_factors = [
            f"Correlated {incident.signal_count} signal(s) in the "
            f"{incident.category.value} domain within the correlation window.",
            f"Value at risk observed: {incident.value_at_risk}.",
        ]
        corrective_actions = [
            "Confirm and execute RB-AIC-POST-INCIDENT-REVIEW-001 (gated) to "
            "schedule the formal review with owners.",
            "Validate that monitoring detected the condition within SLO.",
            "Capture durable corrective actions and assign owners in the "
            "incident register.",
        ]
        review = PostIncidentReview(
            incident_id=incident.incident_id,
            title=incident.title,
            severity=incident.severity,
            category=incident.category,
            summary=summary,
            timeline=incident.timeline,
            contributing_factors=contributing_factors,
            corrective_actions=corrective_actions,
            detection_to_triage_seconds=elapsed,
            signal_count=incident.signal_count,
        )
        signable = review.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        review.lick_signature = self._signer.sign(signable).to_dict()
        return review
