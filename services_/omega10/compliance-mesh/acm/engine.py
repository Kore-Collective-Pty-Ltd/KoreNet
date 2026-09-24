"""Engine orchestration — produces a signed, persisted ComplianceReport.

Flow:
  compliance snapshot -> sanctions/PEP screening -> KYC completeness
  -> transaction-monitoring alerts -> obligation status
  -> overall risk -> propose-only remediation -> LICK signature -> persist -> emit.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from .config import Settings
from .events import EventPublisher
from .models import (
    ComplianceReport,
    ComplianceSnapshot,
    ObligationState,
    ObligationStatus,
    RiskLevel,
)
from .monitoring import TransactionMonitor
from .persistence import Repository
from .runbooks import RemediationProposer
from .screening import Screener
from .security import LickSigner, SecurityError
from .upstream import UpstreamClient


def _overall_risk(
    screening_hits: int, alerts_max: float, kyc_flagged: int, overdue: int
) -> RiskLevel:
    if screening_hits > 0 or alerts_max >= 0.9:
        return RiskLevel.CRITICAL
    if alerts_max >= 0.8 or overdue > 0:
        return RiskLevel.HIGH
    if alerts_max >= 0.5 or kyc_flagged > 0:
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


class ComplianceEngine:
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
        self._screener = Screener(settings)
        self._monitor = TransactionMonitor(settings)
        self._proposer = RemediationProposer()

    async def analyze_now(
        self, correlation_id: str, persist: bool = True
    ) -> ComplianceReport:
        snap = await self._upstream.snapshot(correlation_id)
        return await self.analyze_snapshot(snap, correlation_id, persist=persist)

    def _obligation_status(self, snap: ComplianceSnapshot) -> List[ObligationStatus]:
        now = datetime.now(timezone.utc)
        out: List[ObligationStatus] = []
        for ob in snap.obligations:
            due = ob.due_date
            if due.tzinfo is None:
                due = due.replace(tzinfo=timezone.utc)
            days = (due - now).total_seconds() / 86400.0
            overdue = ob.state == ObligationState.OVERDUE or (
                ob.state == ObligationState.PENDING and days < 0
            )
            out.append(
                ObligationStatus(
                    id=ob.id,
                    name=ob.name,
                    regulator=ob.regulator,
                    dueDate=ob.due_date,
                    state=ob.state,
                    daysToDue=round(days, 2),
                    overdue=overdue,
                )
            )
        return out

    async def analyze_snapshot(
        self, snap: ComplianceSnapshot, correlation_id: str, persist: bool = True
    ) -> ComplianceReport:
        screening_hits = self._screener.screen(snap.parties, snap.watchlist)
        kyc_gaps = self._screener.kyc_gaps(snap.parties)
        alerts = self._monitor.monitor(snap.transactions)
        obligations = self._obligation_status(snap)

        alerts_max = max((a.risk_score for a in alerts), default=0.0)
        kyc_flagged = sum(1 for g in kyc_gaps if g.flagged)
        overdue = sum(1 for o in obligations if o.overdue)
        overall = _overall_risk(len(screening_hits), alerts_max, kyc_flagged, overdue)

        proposals = self._proposer.propose(
            correlation_id, screening_hits, kyc_gaps, alerts, obligations
        )

        report = ComplianceReport(
            correlationId=correlation_id,
            overallRisk=overall,
            screeningHits=screening_hits,
            kycGaps=kyc_gaps,
            monitoringAlerts=alerts,
            obligations=obligations,
            proposals=proposals,
        )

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

        severity = {
            RiskLevel.CRITICAL: "CRITICAL",
            RiskLevel.HIGH: "HIGH",
            RiskLevel.MEDIUM: "MEDIUM",
            RiskLevel.LOW: "LOW",
        }[overall]

        self._events.emit(
            "acm.compliance.report.generated",
            correlation_id,
            {
                "overallRisk": overall.value,
                "screeningHits": len(screening_hits),
                "kycFlagged": kyc_flagged,
                "monitoringAlerts": len(alerts),
                "overdueObligations": overdue,
                "proposals": [p.runbook_id for p in proposals],
                "signed": bool(self._signer.enabled),
            },
            severity=severity,
        )

        if persist:
            await self._repo.save_report(report)
        return report
