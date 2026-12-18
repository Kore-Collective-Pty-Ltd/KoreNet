"""GraphQL schema (Strawberry) exposing the compliance surface read-only.

Query the latest persisted compliance report. No mutations — ACM makes no
compliance decision and executes nothing.
"""

from __future__ import annotations

from typing import List, Optional

import strawberry


@strawberry.type
class ScreeningHitType:
    party_id: str
    party_name: str
    watchlist_name: str
    list_type: str
    score: float
    matched_on: str


@strawberry.type
class KycGapType:
    party_id: str
    party_name: str
    completeness: float
    missing_fields: List[str]
    flagged: bool


@strawberry.type
class MonitoringAlertType:
    alert_id: str
    rule: str
    party_id: str
    risk_score: float
    detail: str


@strawberry.type
class RemediationType:
    runbook_id: str
    target: str
    rationale: str
    confirmation_phrase: str


@strawberry.type
class ComplianceReportType:
    correlation_id: str
    overall_risk: str
    screening_hits: List[ScreeningHitType]
    kyc_gaps: List[KycGapType]
    monitoring_alerts: List[MonitoringAlertType]
    proposals: List[RemediationType]


@strawberry.type
class Query:
    @strawberry.field(description="Most recent persisted compliance report.")
    async def latest_report(
        self, info: strawberry.Info
    ) -> Optional[ComplianceReportType]:
        repo = info.context["repository"]
        reports = await repo.recent_reports(1)
        if not reports:
            return None
        r = reports[0].get("report", reports[0])
        return ComplianceReportType(
            correlation_id=r.get("correlationId", ""),
            overall_risk=r.get("overallRisk", "LOW"),
            screening_hits=[
                ScreeningHitType(
                    party_id=h["partyId"],
                    party_name=h["partyName"],
                    watchlist_name=h["watchlistName"],
                    list_type=h["listType"],
                    score=h["score"],
                    matched_on=h["matchedOn"],
                )
                for h in r.get("screeningHits", [])
            ],
            kyc_gaps=[
                KycGapType(
                    party_id=g["partyId"],
                    party_name=g["partyName"],
                    completeness=g["completeness"],
                    missing_fields=g.get("missingFields", []),
                    flagged=g["flagged"],
                )
                for g in r.get("kycGaps", [])
            ],
            monitoring_alerts=[
                MonitoringAlertType(
                    alert_id=a["alertId"],
                    rule=a["rule"],
                    party_id=a["partyId"],
                    risk_score=a["riskScore"],
                    detail=a["detail"],
                )
                for a in r.get("monitoringAlerts", [])
            ],
            proposals=[
                RemediationType(
                    runbook_id=p["runbookId"],
                    target=p["target"],
                    rationale=p["rationale"],
                    confirmation_phrase=p["confirmationPhrase"],
                )
                for p in r.get("proposals", [])
            ],
        )


schema = strawberry.Schema(query=Query)
